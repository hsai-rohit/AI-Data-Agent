import sys
from types import SimpleNamespace

import pytest

from backend.app.errors import AgentError
from backend.app.llm import LocalLlamaGenerator, MockGenerator


def test_mock_mode_only_generates_the_documented_preview(test_settings):
    generator = MockGenerator()
    schema = [{"table_name": "sheet_1_sales", "columns": []}]
    assert generator.generate("Show sample rows", schema) == "SELECT * FROM sheet_1_sales LIMIT 5"
    with pytest.raises(AgentError) as caught:
        generator.generate("What was the average?", schema)
    assert caught.value.status_code == 503


def test_local_generator_parses_llama_cpp_completion_response(tmp_path, test_settings, monkeypatch):
    model_path = tmp_path / "demo.gguf"
    model_path.write_bytes(b"test fixture")
    config = type(test_settings)(**{**test_settings.__dict__, "model_path": model_path, "ai_mode": "local"})

    class FakeModel:
        def create_completion(self, **kwargs):
            assert "<schema>" in kwargs["prompt"]
            assert "<question>" in kwargs["prompt"]
            return {"choices": [{"text": "SELECT name FROM people LIMIT 5"}]}

    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=lambda **kwargs: FakeModel()))
    generator = LocalLlamaGenerator(config)
    sql = generator.generate("Show sample rows", [{"table_name": "people", "columns": [{"name": "name", "type": "object"}]}])
    assert sql == "SELECT name FROM people LIMIT 5"


def test_local_model_missing_file_returns_clear_error(test_settings):
    config = type(test_settings)(**{**test_settings.__dict__, "model_path": None, "ai_mode": "local"})
    with pytest.raises(AgentError) as caught:
        LocalLlamaGenerator(config).generate("Show sample rows", [])
    assert caught.value.detail["code"] == "model_unavailable"
