# AI Data Agent

A local-first assistant for exploring CSV files and multi-sheet Excel workbooks with SQL. The backend creates one SQLite database per dataset, exposes schema metadata through FastAPI, and can use an optional llama.cpp GGUF model to generate read-only SQL. The React/Vite UI displays the schema, executed SQL, bounded results, and a basic chart when the result is suitable.

> **Current status:** Local mock mode passed the Docker browser smoke test. See [implementation status](docs/IMPLEMENTATION_STATUS.md) for test results and remaining checks. Real GGUF accuracy has not been measured.

## Features

- CSV and `.xlsx` uploads with request/file, sheet, row, column, cell, dataset-count, and storage limits.
- One SQLite table per non-empty sheet, with original column labels retained in metadata and unique safe SQL identifiers.
- Local JSON dataset catalog with atomic writes; persistent SQLite storage under a configurable data directory.
- Dataset list, schema, query, and delete APIs.
- Explicit `AI_MODE=mock` or `AI_MODE=local`; mock mode only supports a sample-row preview and refuses arbitrary questions.
- Optional local `llama-cpp-python` integration with a configurable `.gguf` path.
- SQLGlot parsing, one-query SELECT/CTE allowlist, per-dataset table checks, SQLite read-only URI, authorizer, query deadline, and result caps.
- Structured request logging, stable API error codes, health endpoints, Docker Compose, and GitHub Actions CI.

## Architecture

```mermaid
flowchart TD
  UI[React and Vite UI] --> API[FastAPI API]
  API --> ING[CSV and Excel ingestion]
  API --> CAT[Dataset catalog]
  API --> GEN[Mock or local SQL generator]
  API --> POLICY[SQL policy and execution]
  ING --> DB[(Per-dataset SQLite)]
  POLICY --> DB
  CAT --> META[(Atomic JSON metadata)]
  GEN --> MODEL[Optional GGUF model]
```

This is a single-user local demo. Dataset UUIDs are identifiers, not authentication. Do not expose the API to an untrusted network without adding authentication and per-user authorization.

## Technology

| Layer | Technology |
|---|---|
| API | Python 3.12, FastAPI, Uvicorn |
| Data | pandas, NumPy, SQLAlchemy, SQLite, openpyxl |
| SQL policy | SQLGlot plus SQLite read-only and authorizer controls |
| Local inference | Optional llama-cpp-python and a user-provided GGUF model |
| UI | React, Vite, Axios, Chart.js |
| Delivery | Docker Compose, GitHub Actions |

## Run locally

Requirements: Python 3.12, Node.js 22, and npm. The backend dependencies install from pinned direct requirements; install requires package-index access.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt
Copy-Item .env.example .env
python -m uvicorn backend.app.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` and `/health` to the local backend at `127.0.0.1:8000`. The app defaults to mock mode; upload [the synthetic sales CSV](examples/synthetic_sales.csv), select it, and ask **Show sample rows**.

### Linux/macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp .env.example .env
python -m uvicorn backend.app.main:app --reload
```

Then, in another terminal, run `cd frontend && npm ci && npm run dev`.

## Local model mode

1. Choose a GGUF model whose license permits your use and whose size/context fit your machine. Model weights are not included in this repository.
2. Install the optional native dependency: `python -m pip install -r backend/requirements-llm.txt`. llama.cpp may require a compiler/toolchain if no compatible wheel is available.
3. Set `AI_MODE=local` and `MODEL_PATH` in `.env`. Relative model paths resolve from the project root.
4. Restart the backend. A missing/invalid model returns a clear error; the application never silently switches to mock mode.

The integration is source-implemented but has not been exercised against a real model in this environment. A generated query can still be wrong; SQL validation limits execution but does not establish answer correctness.

## Docker Compose

With Docker Engine and Compose installed:

```bash
docker compose up --build
```

Open `http://127.0.0.1:8080`. The UI is the only published container port and binds to loopback. SQLite data persists in the `agent-data` volume. Mock mode requires no model or cloud account. Stop with `docker compose down`; `docker compose down -v` also removes the stored dataset volume.

To build the optional local-model backend, set `MODEL_HOST_PATH` to a local GGUF file and run:

```bash
docker compose -f compose.yaml -f compose.model.yaml up --build
```

The model file is mounted read-only and not copied into the image. The optional native llama.cpp build may be platform-dependent and is not CI-verified.

## API

FastAPI's interactive docs are at `http://127.0.0.1:8000/docs` during local development.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health/live` | Process liveness |
| `GET` | `/health/ready` | Configuration readiness and AI mode |
| `POST` | `/api/v1/datasets` | Multipart `file`: CSV or `.xlsx` |
| `GET` | `/api/v1/datasets` | List datasets |
| `GET` | `/api/v1/datasets/{dataset_id}` | Dataset schema/metadata |
| `DELETE` | `/api/v1/datasets/{dataset_id}` | Delete dataset and database |
| `POST` | `/api/v1/datasets/{dataset_id}/queries` | JSON `{"question":"Show sample rows"}` |

Query responses include the executed SQL, columns, rows, truncation flag, `mode`, and optional chart data. Errors use an `error` object with a stable `code` and safe `message`.

Example:

```bash
curl -F "file=@sales.csv" http://127.0.0.1:8000/api/v1/datasets
curl -H "Content-Type: application/json" \
  -d '{"question":"Show sample rows"}' \
  http://127.0.0.1:8000/api/v1/datasets/<dataset-id>/queries
```

## Configuration

Copy `.env.example` to `.env`. Important settings:

| Setting | Default | Meaning |
|---|---|---|
| `AI_MODE` | `mock` | Explicit `mock` or `local` generation mode |
| `DATA_DIR` | `./data` | Application storage; relative paths resolve from project root |
| `MODEL_PATH` | empty | Local `.gguf` file path for local mode |
| `CORS_ORIGINS` | localhost Vite origins | Explicit allowed browser origins; wildcard is rejected |
| `MAX_UPLOAD_BYTES` | 26,214,400 | Maximum uploaded file size in bytes |
| `MAX_ROWS` / `MAX_COLUMNS` | 100,000 / 200 | Per-table limits |
| `MAX_CELLS` | 250,000 | Maximum cells per table to bound parser/database memory |
| `MAX_DATASETS` / `MAX_STORAGE_BYTES` | 100 / 1,073,741,824 | Local catalog and SQLite storage quota |
| `MAX_SHEETS` | 20 | Maximum workbook sheets |
| `MAX_RESULT_ROWS` | 500 | Maximum rows returned by one query |
| `MAX_RESULT_BYTES` | 2,097,152 | Approximate serialized result limit and SQLite value limit |
| `QUERY_TIMEOUT_MS` | 5,000 | SQLite virtual-machine deadline |
| `MAX_QUESTION_CHARS` | 2,000 | Maximum question length |

Docker uploads also pass through Nginx, which caps the entire request body at 26 MiB. See [Docker upload limits](docs/DEPLOYMENT.md#docker-upload-limits) before raising `MAX_UPLOAD_BYTES`.

## Checks

```powershell
python -m pytest --cov=backend.app --cov-report=term-missing
python -m ruff check backend
cd frontend; npm test; npm run lint; npm run build
docker compose build
```

The backend commands require installing `backend/requirements-dev.txt`. Current recorded results and blockers are in `docs/IMPLEMENTATION_STATUS.md`. CI runs backend tests/lint/audit, frontend tests/lint/build, and a Docker build.

## Security and limitations

- The target is one local trusted user. There is no authentication or multi-user ownership model.
- Keep the backend bound to loopback for local runs. Compose publishes only the UI on loopback.
- Upload parsing is bounded by file, sheet, row and column limits, but Excel parsing still runs in-process; this is not a hardened hostile-file sandbox.
- SQL is parsed and then executed through a read-only SQLite connection with authorization and time/result bounds. This is defense in depth, not a formal security certification.
- Mock mode is not natural-language understanding. It only supports a preview query and identifies itself in the response.
- A small synthetic mock benchmark is recorded in [BENCHMARK_RESULTS.md](docs/BENCHMARK_RESULTS.md). Real model accuracy and representative performance measurements are pending. Use synthetic data in portfolio demos.

## Project documents

- [Implementation status](docs/IMPLEMENTATION_STATUS.md)
- [Audit](docs/PROJECT_AUDIT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security](SECURITY.md)
- [Testing](docs/TEST_PLAN.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Benchmark results](docs/BENCHMARK_RESULTS.md)
- [Change history](CHANGELOG.md)
- [Agent guidance](AGENTS.md)
- [Resume and interview guide](docs/RESUME_AND_INTERVIEW_GUIDE.md)
