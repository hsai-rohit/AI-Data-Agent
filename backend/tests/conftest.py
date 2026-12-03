from pathlib import Path

import pytest

from backend.app.catalog import DatasetCatalog
from backend.app.config import Settings


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "agent-data",
        ai_mode="mock",
        model_path=None,
        cors_origins=("http://localhost:5173",),
        max_upload_bytes=1_000_000,
        max_rows=100,
        max_columns=20,
        max_cells=1_000,
        max_sheets=5,
        max_result_rows=50,
        max_result_bytes=100_000,
        query_timeout_ms=2_000,
        max_question_chars=500,
        max_datasets=10,
        max_storage_bytes=10_000_000,
        log_level="CRITICAL",
    )


@pytest.fixture
def test_catalog(test_settings):
    return DatasetCatalog(test_settings)
