from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    try:
        value = int(raw) if raw is not None else default
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    ai_mode: str
    model_path: Path | None
    cors_origins: tuple[str, ...]
    max_upload_bytes: int
    max_rows: int
    max_columns: int
    max_cells: int
    max_sheets: int
    max_result_rows: int
    max_result_bytes: int
    query_timeout_ms: int
    max_question_chars: int
    max_datasets: int
    max_storage_bytes: int
    log_level: str

    @property
    def datasets_dir(self) -> Path:
        return self.data_dir / "datasets"

    @property
    def metadata_path(self) -> Path:
        return self.data_dir / "datasets_meta.json"

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data"))).expanduser()
        if not data_dir.is_absolute():
            data_dir = PROJECT_ROOT / data_dir
        data_dir = data_dir.resolve()
        model_raw = os.getenv("MODEL_PATH", "").strip()
        model_path = Path(model_raw).expanduser() if model_raw else None
        if model_path is not None and not model_path.is_absolute():
            model_path = PROJECT_ROOT / model_path
        mode = os.getenv("AI_MODE", "mock").strip().lower()
        if mode not in {"mock", "local"}:
            raise ValueError("AI_MODE must be either 'mock' or 'local'")
        origins = tuple(
            origin.strip().rstrip("/")
            for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip()
        )
        if "*" in origins:
            raise ValueError("CORS_ORIGINS must list explicit origins; wildcard is not supported")
        return cls(
            data_dir=data_dir,
            ai_mode=mode,
            model_path=model_path.resolve() if model_path else None,
            cors_origins=origins,
            max_upload_bytes=_positive_int("MAX_UPLOAD_BYTES", 25 * 1024 * 1024),
            max_rows=_positive_int("MAX_ROWS", 100_000),
            max_columns=_positive_int("MAX_COLUMNS", 200),
            max_cells=_positive_int("MAX_CELLS", 250_000),
            max_sheets=_positive_int("MAX_SHEETS", 20),
            max_result_rows=_positive_int("MAX_RESULT_ROWS", 500),
            max_result_bytes=_positive_int("MAX_RESULT_BYTES", 2 * 1024 * 1024),
            query_timeout_ms=_positive_int("QUERY_TIMEOUT_MS", 5_000),
            max_question_chars=_positive_int("MAX_QUESTION_CHARS", 2_000),
            max_datasets=_positive_int("MAX_DATASETS", 100),
            max_storage_bytes=_positive_int("MAX_STORAGE_BYTES", 1024 * 1024 * 1024),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )


settings = Settings.from_env()
settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.datasets_dir.mkdir(parents=True, exist_ok=True)
