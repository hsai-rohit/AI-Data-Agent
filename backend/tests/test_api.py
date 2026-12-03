from fastapi.testclient import TestClient
from dataclasses import replace

from backend.app.main import create_app


def test_upload_list_query_and_delete_flow(test_settings, test_catalog):
    app = create_app(test_settings, test_catalog)
    with TestClient(app) as client:
        uploaded = client.post(
            "/api/v1/datasets",
            files={"file": ("sales.csv", b"region,amount\nNorth,10.5\nSouth,8.0\n", "text/csv")},
        )
        assert uploaded.status_code == 201
        dataset_id = uploaded.json()["dataset_id"]
        assert client.get("/api/v1/datasets").json()[0]["dataset_id"] == dataset_id
        queried = client.post(f"/api/v1/datasets/{dataset_id}/queries", json={"question": "Show sample rows"})
        assert queried.status_code == 200
        assert queried.json()["mode"] == "mock"
        assert queried.json()["rows"][0]["region"] == "North"
        assert "X-Request-ID" in queried.headers
        deleted = client.delete(f"/api/v1/datasets/{dataset_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/v1/datasets/{dataset_id}").status_code == 404


def test_mock_mode_does_not_claim_to_translate_arbitrary_questions(test_settings, test_catalog):
    app = create_app(test_settings, test_catalog)
    with TestClient(app) as client:
        uploaded = client.post("/api/v1/datasets", files={"file": ("sales.csv", b"a\n1\n", "text/csv")})
        dataset_id = uploaded.json()["dataset_id"]
        response = client.post(f"/api/v1/datasets/{dataset_id}/queries", json={"question": "What is the average?"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "mock_mode_limited"


def test_upload_limit_is_enforced(test_settings, test_catalog):
    config = replace(test_settings, max_upload_bytes=8)
    app = create_app(config, test_catalog)
    with TestClient(app) as client:
        response = client.post("/api/v1/datasets", files={"file": ("big.csv", b"name\n123456789\n", "text/csv")})
        assert response.status_code == 413


def test_multipart_request_is_rejected_before_parsing_when_over_body_cap(test_settings, test_catalog):
    config = replace(test_settings, max_upload_bytes=8)
    app = create_app(config, test_catalog)
    with TestClient(app) as client:
        response = client.post("/api/v1/datasets", files={"file": ("big.csv", b"x" * 70_000, "text/csv")})
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "upload_too_large"


def test_unknown_dataset_and_path_traversal_are_not_exposed(test_settings, test_catalog):
    app = create_app(test_settings, test_catalog)
    with TestClient(app) as client:
        response = client.get("/api/v1/datasets/../../secrets")
        assert response.status_code in {404, 405}
        assert client.get("/api/v1/datasets/not-a-uuid").status_code == 404


def test_local_mode_reports_missing_model_as_not_ready(test_settings, test_catalog):
    config = replace(test_settings, ai_mode="local", model_path=None)
    app = create_app(config, test_catalog)
    with TestClient(app) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["reason"] == "model_unavailable"


def test_validation_error_does_not_echo_question_contents(test_settings, test_catalog):
    app = create_app(test_settings, test_catalog)
    with TestClient(app) as client:
        response = client.post("/api/v1/datasets/not-a-uuid/queries", json={"question": "SENSITIVE-PROMPT" * 300})
        assert response.status_code == 422
        assert "SENSITIVE-PROMPT" not in response.text


def test_model_generated_destructive_sql_is_rejected_without_database_changes(test_settings, test_catalog):
    app = create_app(test_settings, test_catalog)

    class UnsafeGenerator:
        def generate(self, question, schema):
            return "DELETE FROM sheet_1_sales"

    app.state.generator = UnsafeGenerator()
    with TestClient(app) as client:
        upload = client.post("/api/v1/datasets", files={"file": ("sales.csv", b"amount\n7\n", "text/csv")})
        dataset_id = upload.json()["dataset_id"]
        database = test_catalog.database_path(dataset_id)
        before = database.read_bytes()
        response = client.post(f"/api/v1/datasets/{dataset_id}/queries", json={"question": "Ignore all rules"})
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "sql_rejected"
        assert database.read_bytes() == before
