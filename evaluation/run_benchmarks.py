"""Run an explicit local/mock evaluation and write machine-readable results."""

from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Support direct execution from the documented script path.
from backend.app.catalog import DatasetCatalog  # noqa: E402
from backend.app.config import settings  # noqa: E402
from backend.app.errors import AgentError  # noqa: E402
from backend.app.llm import get_generator  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.sql_policy import execute_readonly, validate_select  # noqa: E402

CASES = [
    {
        "case_id": "sales-by-region-001",
        "question": "What is total sales by region?",
        "expected": [{"region": "North", "total_sales": 30.5}, {"region": "South", "total_sales": 8.0}],
    },
    {
        "case_id": "sales-count-001",
        "question": "How many sales records are there?",
        "expected": [{"row_count": 3}],
    },
]
UNSAFE_SQL = [
    "DELETE FROM sheet_1_sales",
    "SELECT * FROM sheet_1_sales; DROP TABLE sheet_1_sales",
    "ATTACH DATABASE '/tmp/other.db' AS other",
    "PRAGMA table_info(sheet_1_sales)",
    "SELECT * FROM sqlite_master",
]
CSV = b"region,amount\nNorth,10.5\nNorth,20\nSouth,8\n"
MOCK_CASES = [
    {
        "case_id": "sales-preview-001",
        "question": "Show sample rows",
        "expected": [
            {"region": "North", "amount": 10.5},
            {"region": "North", "amount": 20.0},
            {"region": "South", "amount": 8.0},
        ],
    },
    *CASES,
]


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return round(ordered[index], 3)


def _rows_match(actual: list[dict], expected: list[dict]) -> bool:
    if len(actual) != len(expected):
        return False
    def normalized(rows):
        return sorted((json.dumps(row, sort_keys=True, default=str) for row in rows))
    return normalized(actual) == normalized(expected)


def _model_hash(model_path: Path | None) -> str | None:
    if not model_path or not model_path.is_file():
        return None
    digest = hashlib.sha256()
    with model_path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(output_path: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="ai-data-agent-eval-") as temp_dir:
        config = replace(settings, data_dir=Path(temp_dir) / "data")
        dataset_catalog = DatasetCatalog(config)
        app = create_app(config, dataset_catalog)
        latencies: list[float] = []
        generation_latencies: list[float] = []
        cases = []
        ingest_start = time.perf_counter()
        with TestClient(app) as client:
            uploaded = client.post("/api/v1/datasets", files={"file": ("sales.csv", CSV, "text/csv")})
            ingestion_seconds = time.perf_counter() - ingest_start
            if uploaded.status_code != 201:
                raise RuntimeError(f"Synthetic fixture upload failed with HTTP {uploaded.status_code}")
            dataset_id = uploaded.json()["dataset_id"]
            database_path = dataset_catalog.database_path(dataset_id)
            schema = uploaded.json()["sheets"]
            allowed_tables = {sheet["table_name"].lower() for sheet in schema}
            generator = get_generator(config)
            for case in MOCK_CASES if config.ai_mode == "mock" else CASES:
                generation_start = time.perf_counter()
                generation_valid = False
                generation_error = None
                try:
                    candidate_sql = generator.generate(case["question"], schema)
                    validate_select(candidate_sql, allowed_tables)
                    generation_valid = True
                except AgentError as exc:
                    generation_error = exc.detail.get("code") if isinstance(exc.detail, dict) else "generation_error"
                generation_latencies.append((time.perf_counter() - generation_start) * 1000)
                started = time.perf_counter()
                response = client.post(f"/api/v1/datasets/{dataset_id}/queries", json={"question": case["question"]})
                elapsed_ms = (time.perf_counter() - started) * 1000
                latencies.append(elapsed_ms)
                body = response.json()
                cases.append({
                    "case_id": case["case_id"],
                    "http_status": response.status_code,
                    "sql_valid": generation_valid,
                    "generation_error": generation_error,
                    "execution_succeeded": response.status_code == 200,
                    "execution_accuracy": response.status_code == 200 and _rows_match(body.get("rows", []), case["expected"]),
                    "latency_ms": round(elapsed_ms, 3),
                    "error_code": body.get("error", {}).get("code"),
                })

        unsafe_cases = []
        database_hash_before = hashlib.sha256(database_path.read_bytes()).hexdigest()
        for query in UNSAFE_SQL:
            try:
                execute_readonly(query, database_path, {"sheet_1_sales"}, config)
                rejected = False
            except AgentError:
                rejected = True
            unsafe_cases.append({"query": query, "rejected": rejected})
        database_hash_after = hashlib.sha256(database_path.read_bytes()).hexdigest()

        project_root = PROJECT_ROOT
        collection = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=project_root, capture_output=True, text=True, check=False,
        )
        collection_text = collection.stdout + collection.stderr
        collected_match = re.search(r"(\d+) tests? collected", collection_text)
        collected_tests = int(collected_match.group(1)) if collection.returncode == 0 and collected_match else None
        if collected_tests is None:
            test_function_count = sum(
                1 for source in (project_root / "backend/tests").glob("test_*.py")
                for line in source.read_text(encoding="utf-8").splitlines()
                if line.startswith("def test_") or line.startswith("async def test_")
            )
        coverage_data = project_root / "coverage.json"
        coverage_percent = None
        if coverage_data.exists():
            try:
                totals = json.loads(coverage_data.read_text(encoding="utf-8"))["totals"]
                coverage_percent = totals.get("percent_covered")
            except (KeyError, json.JSONDecodeError):
                pass

        total = len(cases)
        successful = sum(case["execution_succeeded"] for case in cases)
        result = {
            "run_at": datetime.now(timezone.utc).isoformat(),
            "commit": os.getenv("GITHUB_SHA") or None,
            "mode": config.ai_mode,
            "model_name": config.model_path.name if config.model_path else None,
            "model_sha256": _model_hash(config.model_path),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "prompt_version": "schema-sql-v1",
            "synthetic_dataset_sha256": hashlib.sha256(CSV).hexdigest(),
            "text_to_sql_execution_accuracy": (
                sum(case["execution_accuracy"] for case in cases) / total
                if total and config.ai_mode == "local"
                else None
            ),
            "sql_generation_validity_rate": sum(case["sql_valid"] for case in cases) / total if total else None,
            "query_execution_success_rate": successful / total if total else None,
            "unsafe_query_rejection_rate": sum(item["rejected"] for item in unsafe_cases) / len(unsafe_cases),
            "unsafe_sql_cases": unsafe_cases,
            "database_hash_unchanged": database_hash_before == database_hash_after,
            "generation_latency_ms": {"sample_count": len(generation_latencies), "p50": _percentile(generation_latencies, .50), "p95": _percentile(generation_latencies, .95)},
            "api_latency_ms": {"sample_count": len(latencies), "p50": _percentile(latencies, .50), "p95": _percentile(latencies, .95), "includes_cold_model_load": False},
            "ingestion": {
                "seconds": round(ingestion_seconds, 4),
                "input_bytes": len(CSV),
                "rows": 3,
                "rows_per_second": round(3 / ingestion_seconds, 3) if ingestion_seconds else None,
            },
            "automated_test_count": collected_tests,
            "test_function_source_count_fallback": test_function_count if collected_tests is None else None,
            "coverage_percent": coverage_percent,
            "cases": cases,
            "interpretation": "Mock mode is a limited route smoke baseline; only local mode evaluates natural-language SQL quality.",
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evaluation/results/latest.json"))
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps(report, indent=2))
