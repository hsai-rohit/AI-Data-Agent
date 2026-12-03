# Target Architecture

## Design choice

Use a **modular monolith**: one FastAPI process and one React application, with clear backend boundaries. Keep SQLite as the per-dataset analytical store. This retains the current stack and makes local execution and portfolio review straightforward. No message broker, service mesh, or cloud dependency is needed.

## Component view

```mermaid
flowchart TD
  UI[React and Vite UI] --> API[FastAPI routes]
  API --> ING[Ingestion service]
  API --> CAT[Dataset catalog]
  API --> GEN[SQL generation service]
  API --> POL[SQL policy and execution]
  ING --> DB[(Per-dataset SQLite)]
  CAT --> META[(Atomic metadata store)]
  GEN --> LLM[llama.cpp local model]
  POL --> DB
  API --> LOG[Structured logs and health]
```

The diagram describes the target, not the current implementation.

## Suggested module layout

```text
backend/
  app/
    main.py                 # app factory and lifespan
    api/routes/             # upload, datasets, query, health
    core/config.py          # validated settings and paths
    core/logging.py         # redacted structured logs/request ID
    schemas/                # Pydantic request/response models
    services/ingestion.py   # parsers, validation, cleaning, atomic commit
    services/catalog.py     # metadata and safe dataset file operations
    services/sql_generation.py
    services/sql_policy.py  # parse, authorizer, limits, execution
    storage/sqlite.py       # engine/connection construction
  tests/
```

Keep UI changes within current React/Vite project. Do not introduce a second database server.

## Request flows

### Import

1. API validates extension, content signature, request size and declared format.
2. Ingestion streams to a temporary file inside a private temp directory under the configured data root; it enforces limits while reading.
3. Parser reads CSV or workbook with explicit engines and bounded sheets/rows/columns.
4. Cleaning creates unique safe identifiers while retaining original labels and data-quality notes. It avoids coercing numeric columns into datetimes solely because a parser accepts them.
5. A temporary SQLite file is created, tables and schema metadata are written, and integrity is checked.
6. The DB file is atomically moved to its dataset UUID path; metadata is atomically committed. Failure removes temporary artifacts and does not publish the dataset.

### Query

1. API validates dataset ID, question length, and requested result bounds.
2. Catalog confirms the dataset exists and resolves its DB path only from trusted metadata under the configured root.
3. Schema-only context and question are sent to the configured generator. Prompt templates are versioned; uploaded labels and question are untrusted data.
4. Generator returns one SQL statement plus provenance (`local` or `mock`). No failure silently switches modes.
5. Policy parses and validates the statement, then opens the dataset with SQLite read-only mode, installs an authorizer, sets a progress handler/deadline, and enforces row/byte caps.
6. API maps execution errors to stable safe responses and logs a request ID without result rows or prompt contents.
7. UI displays source mode, SQL, results and optional chart; oversized results show truncation/pagination state.

### Delete

The catalog resolves a known dataset ID; deletion verifies canonical paths are descendants of the configured data root, closes active connections, removes DB and upload temp artifacts, and atomically updates metadata. The operation is idempotent for an already missing dataset.

## Storage and metadata

- `DATA_DIR` is an absolute configurable path; default is a project-local `data/` directory for development and a mounted volume in Compose.
- Use a metadata repository abstraction. For this small single-user application, JSON may remain if writes are atomic and locked; SQLite metadata is an optional later choice if concurrent workers are introduced.
- Store one SQLite file per dataset, created with generated UUID paths. Do not accept paths from API requests or model output.
- Keep source uploads only if needed for reprocessing; otherwise delete temporary source bytes after successful ingestion. Define retention explicitly.
- Metadata records original filename as display-only input, content type, hash, upload time, format, sheets/tables, original and normalized columns, inferred types and warnings. Avoid storing sample values by default.

## API outline (target)

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health/live` | Process is alive. |
| `GET` | `/health/ready` | Configuration and storage are usable; no secret/model contents returned. |
| `POST` | `/api/v1/datasets` | Upload CSV or Excel. |
| `GET` | `/api/v1/datasets` | List owned/local datasets with bounded metadata. |
| `GET` | `/api/v1/datasets/{id}` | Schema and import diagnostics. |
| `DELETE` | `/api/v1/datasets/{id}` | Safely delete dataset. |
| `POST` | `/api/v1/datasets/{id}/queries` | Generate, validate, execute SQL and return bounded rows. |

Versioning is recommended before the current prototype API changes. Add Pydantic models, request IDs and consistent error envelopes.

## Configuration

Use validated environment-based settings (for example `pydantic-settings` if selected, or a small typed settings module) for `APP_ENV`, `DATA_DIR`, `AI_MODE`, `MODEL_PATH`, `CORS_ORIGINS`, `MAX_UPLOAD_BYTES`, `MAX_SHEETS`, `MAX_ROWS`, `MAX_COLUMNS`, `MAX_RESULT_ROWS`, `QUERY_TIMEOUT_MS`, and log level. Defaults should support localhost only. Validate incompatible values at startup. Never log secrets or expose full local paths to clients.

## Deployment shape

Compose runs a backend API and frontend static server/proxy with an explicit same-origin or tightly scoped CORS arrangement. Backend runs non-root, mounts only the data volume as writable, exposes a health endpoint, and does not bake datasets or GGUF weights into the image. The model is mounted read-only or omitted in mock mode. Document CPU/RAM needs; do not claim an arbitrary GGUF will fit.

## Operational boundaries

- Initial target is one local user and one backend process. JSON metadata locking is sufficient only under this assumption.
- Multi-user or public deployment requires authentication, ownership checks, quotas, rate limits, secure session/CSRF design where relevant, and stronger metadata/storage concurrency before exposure.
- SQLite read-only mode protects data integrity, but parser resource limits and OS/container resource limits are also necessary.
- Logs contain request ID, operation, duration, row count and outcome only; prompts, uploaded values and returned cell values are excluded by default.
