from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from typing import Any

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .catalog import DatasetCatalog, catalog
from .config import Settings, settings
from .errors import AgentError
from .ingestion import ingest_dataset
from .llm import get_generator
from .sql_policy import execute_readonly


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2_000)


class RequestBodyTooLarge(Exception):
    pass


class UploadBodyLimitMiddleware:
    """Bound multipart bytes before Starlette parses/spools uploaded files."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("method") != "POST" or scope.get("path") != "/api/v1/datasets":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        length = headers.get(b"content-length")
        if length:
            try:
                if int(length) > self.max_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message.get("type") == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send):
        body = b'{"error":{"code":"upload_too_large","message":"Upload request exceeds the configured size limit."}}'
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def create_app(config: Settings = settings, dataset_catalog: DatasetCatalog = catalog) -> FastAPI:
    logging.basicConfig(level=getattr(logging, config.log_level, logging.INFO), format="%(message)s")
    logger = logging.getLogger("ai_data_agent")
    app = FastAPI(
        title="AI Data Agent",
        description="Local-first analytics over uploaded CSV and Excel datasets.",
        version="1.0.0",
    )
    app.state.config = config
    app.state.catalog = dataset_catalog
    app.state.generator = get_generator(config)
    app.state.ingestion_slots = threading.BoundedSemaphore(1)
    app.state.query_slots = threading.BoundedSemaphore(4)
    app.add_middleware(UploadBodyLimitMiddleware, max_bytes=config.max_upload_bytes + 64 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))[:100]
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            logger.error(json.dumps({"event": "request_failed", "request_id": request_id}))
            raise
        response.headers["X-Request-ID"] = request_id
        logger.info(json.dumps({
            "event": "request_completed",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round((time.monotonic() - started) * 1000, 2),
        }))
        return response

    @app.exception_handler(AgentError)
    async def agent_error_handler(request: Request, exc: AgentError):
        del request
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": "request_failed", "message": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content={"error": detail})

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        del request, exc
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": "Request fields are missing or invalid."}})

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        request_id = request.headers.get("X-Request-ID", "unknown")
        logger.error(json.dumps({"event": "unhandled_error", "request_id": request_id, "error_type": type(exc).__name__}))
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "The request could not be completed."}})

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready():
        if config.ai_mode == "local" and (config.model_path is None or not config.model_path.is_file()):
            return JSONResponse(status_code=503, content={"status": "not_ready", "mode": config.ai_mode, "reason": "model_unavailable"})
        return {"status": "ready", "mode": config.ai_mode}

    @app.get("/api/v1/datasets")
    def list_datasets() -> list[dict[str, Any]]:
        return dataset_catalog.list()

    @app.post("/api/v1/datasets", status_code=201)
    async def upload_dataset(file: UploadFile = File(...)) -> dict[str, Any]:
        filename = (file.filename or "upload").replace("\\", "/").split("/")[-1]
        if not filename:
            raise AgentError(400, "invalid_filename", "A filename is required.")
        if len(dataset_catalog.list()) >= config.max_datasets:
            raise AgentError(409, "dataset_limit_reached", "Delete a dataset before uploading another one.")
        if not app.state.ingestion_slots.acquire(blocking=False):
            raise AgentError(429, "ingestion_busy", "The application is processing the maximum number of uploads.")
        try:
            content = bytearray()
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > config.max_upload_bytes:
                    raise AgentError(413, "upload_too_large", f"Upload exceeds the {config.max_upload_bytes} byte limit.")
            if not content:
                raise AgentError(400, "empty_upload", "The uploaded file is empty.")
            result = await run_in_threadpool(ingest_dataset, filename, bytes(content), config, dataset_catalog)
        finally:
            app.state.ingestion_slots.release()
        logger.info(json.dumps({"event": "dataset_ingested", "dataset_id": result["dataset_id"], "format": result["format"], "sheet_count": len(result["sheets"])}))
        return result

    @app.get("/api/v1/datasets/{dataset_id}")
    def get_dataset(dataset_id: str) -> dict[str, Any]:
        metadata = dataset_catalog.get(dataset_id)
        if metadata is None:
            raise AgentError(404, "dataset_not_found", "Dataset was not found.")
        return metadata

    @app.delete("/api/v1/datasets/{dataset_id}", status_code=204)
    def delete_dataset(dataset_id: str):
        if not dataset_catalog.get(dataset_id):
            raise AgentError(404, "dataset_not_found", "Dataset was not found.")
        try:
            dataset_catalog.delete(dataset_id)
        except OSError as exc:
            raise AgentError(500, "delete_failed", "Dataset could not be deleted.") from exc
        return Response(status_code=204)

    @app.post("/api/v1/datasets/{dataset_id}/queries")
    def query_dataset(dataset_id: str, body: QueryRequest) -> dict[str, Any]:
        if len(body.question.strip()) > config.max_question_chars:
            raise AgentError(413, "question_too_long", "Question exceeds the configured length limit.")
        metadata = dataset_catalog.get(dataset_id)
        if metadata is None:
            raise AgentError(404, "dataset_not_found", "Dataset was not found.")
        db_path = dataset_catalog.database_path(dataset_id)
        if not db_path.is_file():
            raise AgentError(500, "database_unavailable", "Dataset storage is missing.")
        if not app.state.query_slots.acquire(blocking=False):
            raise AgentError(429, "query_busy", "The application is processing the maximum number of queries.")
        try:
            schema = metadata.get("sheets", [])
            generated_sql = app.state.generator.generate(body.question.strip(), schema)
            tables = {sheet["table_name"].lower() for sheet in schema}
            result = execute_readonly(generated_sql, db_path, tables, config)
            result["mode"] = config.ai_mode
            result["truncated"] = bool(result["truncated"])
            if len(result["columns"]) >= 2 and result["rows"]:
                first, second = result["columns"][:2]
                values = [row.get(second) for row in result["rows"]]
                if all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values if value is not None):
                    result["chart"] = {
                        "type": "bar",
                        "labels": [str(row.get(first, "")) for row in result["rows"]],
                        "values": [value if value is not None else 0 for value in values],
                    }
            return result
        finally:
            app.state.query_slots.release()

    return app


app = create_app()
