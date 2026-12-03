# Project Audit — AI Data Agent

**Audit date:** 2026-12-03
**Scope:** Initial baseline review of the checkout available at the project workspace, including `backend/main.py`, frontend source/manifests, metadata JSON, README, and repository inventory. The attached 65.7 MB ZIP could not be materialized, so ZIP-to-checkout equivalence remains unverified. Implementation work added files and changed source after this baseline; current completion and verification status is in `IMPLEMENTATION_STATUS.md`.

## Executive summary

The checkout is a small single-process prototype, not yet a reliable portfolio application. It contains one FastAPI module, one React screen, a Vite build, and seed metadata. The backend has the outline of Excel ingestion, SQLite persistence, schema metadata, a local llama.cpp attempt, SQL execution, and chart suggestions. The main path is incomplete: CSV is not accepted, required backend dependencies are absent from `requirements.txt`, the LLM response is parsed using the wrong response shape and will normally fall back to a fixed mock query, and the read-only SQL check is a keyword filter rather than a secure execution boundary. Uploads and queries have no size, row, time, or result limits; datasets are not authenticated or isolated by user; paths and CORS are development-only assumptions. No tests, Docker files, CI workflow, or usable README are present.

**Recommendation:** preserve the stack and evolve this into a modular monolith. First establish repeatable configuration, storage paths, dependency pins, ingestion correctness, and explicit mock mode. Then fix and isolate model integration, enforce SQLite read-only execution with an authorizer and resource limits, and add test coverage before containerization and CI.

## Repository inventory and architecture

Observed files (excluding virtual environments, generated build output and caches):

| Area | Observed contents | Finding |
|---|---|---|
| Root | `README.md`, `requirements.txt`, `.gitignore` | README contains only `# AI-Data-Agent`; requirements are incomplete. |
| Backend | `backend/main.py`, `datasets_meta.json`, `datasets_meta_backup.json`; empty-looking `models`, `uploads`, `datasets_db` directories | One file owns API, preprocessing, metadata persistence, LLM setup, SQL checks and database access. No backend package structure or tests. |
| Frontend | `frontend/src/App.jsx`, CSS, `main.jsx`, `package.json`, `package-lock.json`, Vite and ESLint config | One screen directly calls a hard-coded localhost API. Upload UI accepts Excel extensions only. |
| Generated | `frontend/dist` | Existing Vite build output is present in the checkout, but not verified as current or deployable. |
| Developer config | `.vscode/launch.json`, `.vscode/settings.json` | Launch configuration appears inconsistent: it launches `backend/main.py` as the program while passing `run uvicorn ...` as script arguments. |
| Missing | Tests, Docker/Compose, Actions, API docs beyond FastAPI defaults, example datasets, model instructions | No repeatable verification or deployment path. |

At baseline, `git ls-files` showed only `README.md` as tracked in this checkout; the other project files appeared untracked. This affects provenance and means repository history did not establish those files as committed project state. Do not blindly commit generated data, model files, uploads, or private datasets.

### Execution flow inferred from source

1. Importing `backend/main.py` creates relative `uploads/` and `datasets_db/` directories and loads relative `datasets_meta.json` from the current working directory.
2. `POST /upload` reads the entire uploaded file into memory, writes it with a generated UUID filename ending in `.xlsx`, reads every workbook sheet through pandas, attempts to clean each non-empty sheet, writes each frame to a SQLite table, and saves metadata JSON.
3. `GET /datasets/{dataset_id}/schema` returns metadata for a UUID present in the process-global dictionary.
4. `POST /query` constructs a schema prompt for a global `local_llama` if available; otherwise, or on model error, it generates a fixed query against the first column of the first table. It then runs a lexical read-only check and passes SQL to pandas/SQLAlchemy against the dataset path.
5. The response includes SQL text, all result columns and rows, and a simple bar-chart suggestion when the first output column is string-like and the second numeric.
6. The React page uploads one Excel file, shows the returned samples, sends a question and renders SQL, all returned rows, and an optional bar chart.

This is a source-level flow only. Endpoints, packaging, and UI behavior have not been exercised.

## Feature status

| Feature | Status | Evidence and limitation |
|---|---|---|
| FastAPI app and upload/schema/query routes | Implemented but unverified | Routes are present in `backend/main.py`; backend dependencies are not installed in the active Python environment. |
| Excel workbook / multi-sheet ingestion | Partially implemented | `pd.read_excel(..., sheet_name=None)` and per-sheet tables exist. No file signature, extension/MIME validation, byte cap, sheet/row cap, cleanup, or atomic rollback. Empty sheets are skipped. |
| CSV ingestion | Missing | No CSV route or parser; frontend `accept` excludes CSV. |
| Data cleaning | Implemented but broken for some values | Drops all-empty columns and normalizes names; date inference precedes numeric inference and can turn small integers (e.g. ages) into timestamps. `datasets_meta.json` samples show `age: 25` rendered as a 1970 timestamp. Numeric parsing strips all non-numeric characters, risking semantic corruption. Duplicate normalized column names are not resolved. |
| SQLite storage / dataset management | Partially implemented | Per-upload DB path and tables are written; there is no dataset listing, deletion, retention policy, migration, backup strategy, integrity check, or recovery after partial failure. |
| Metadata persistence | Partially implemented | A JSON file is loaded once at import and rewritten directly. It is not atomic or concurrency-safe; process memory can become stale across workers. Relative paths depend on process CWD. |
| Schema extraction | Implemented but unverified | Table names and cleaned column names plus three sample rows are returned. No SQLite introspection or explicit type/nullability metadata. Samples may expose sensitive values. |
| Local llama.cpp setup | Broken / unverified | Hard-coded model path and model filename; initialization errors are swallowed. `response` from llama-cpp is normally a dictionary, but `list(response)` yields keys; the code then looks for `choices` in the first key, so SQL text is not extracted. On no text it silently selects mock SQL. |
| Explicit mock mode | Missing | Mock fallback is implicit and indistinguishable from a real model response. It ignores the question. |
| SQL generation | Partially implemented | Prompt and extraction helpers exist, but effective generation is not demonstrated and does not constrain the output contract robustly. Schema content and question are untrusted prompt input. |
| Read-only SQL | Broken as a security control | Regex blocks selected words anywhere in text. It is brittle, can reject harmless identifiers/literals, is not a SQLite authorization boundary, and does not impose read-only connection, one-statement, row, memory, or time limits. |
| Results and charts | Partially implemented | All rows are materialized and serialized. The chart heuristic only detects one string+numeric column ordering and may create large charts. |
| Frontend | Partially implemented | Upload, query, table and bar chart components exist. API URL is hard-coded; no CSV, dataset picker, pagination, accessible status/error flow, timeout, or request cancellation. Browser `alert` is used for errors. |
| Dependencies | Broken / incomplete | `requirements.txt` omits pandas, SQLAlchemy, Excel reader (`openpyxl`), and `python-multipart` needed for `UploadFile`/`Form`. Python 3.12 is active in this environment but the pinned NumPy 1.25.0 is not a reliable Python 3.12 choice. |
| Frontend dependency reproducibility | Implemented but unverified | `package-lock.json` exists. Vite 7 requires a supported modern Node version; environment Node 22.19.0 is compatible by major family, but build/lint were not run. |
| Automated tests | Missing | No test files or test configuration found. |
| Docker, CI/CD, observability | Missing | No Dockerfile, Compose, Actions workflow, structured logging, metrics, or health/readiness endpoints found. |
| Documentation / portfolio readiness | Missing | README is a 15-byte title only; no setup, design, API, model, security, evaluation, deployment, or limitations guidance. |

## Dependency and compatibility findings

`requirements.txt` pins FastAPI 0.111.0, Uvicorn 0.24.0, llama-cpp-python 0.3.13, NumPy 1.25.0 and a few transitive/support packages, but does not declare the packages imported directly by the backend: pandas and SQLAlchemy. Excel support also needs an engine such as `openpyxl`; multipart uploads need `python-multipart`. Add a supported Python version declaration and lock/resolution strategy. Select a NumPy release compatible with the chosen Python runtime, and validate llama-cpp wheels/build instructions for the target OS/CPU. Avoid relying on ambient packages.

The active Python 3.12 environment had only part of the runtime stack. pandas, SQLAlchemy, openpyxl, SQLGlot, and pytest were missing; FastAPI, Uvicorn, NumPy, python-dotenv, and llama-cpp-python were present in the local virtual environment. An attempted package install later failed because package-index DNS/network access was unavailable. See `IMPLEMENTATION_STATUS.md` for actual frontend and syntax-check results.

## Priority issues

### P0 — resolve before exposing the app to untrusted inputs

- Replace the SQL keyword filter with parsed single-statement validation plus SQLite read-only mode and an SQLite authorizer that permits only required read operations. Apply query deadlines and row/column/result-size caps.
- Enforce upload byte, sheet, row, column and processing-time limits; validate content by signature/parser; store with generated names; clean temporary uploads; make ingestion atomic and clean partial files/DBs on failure.
- Make data access boundaries explicit. In a local single-user demo, state that the app has no authentication. Do not expose it to a shared network. For multi-user deployment, add authenticated ownership checks and per-user dataset authorization before any dataset lookup.
- Fix implicit mock fallback: use an explicit `AI_MODE=mock|local` setting and surface model failure as a clear error in local mode.

### P1 — correctness and reproducibility

- Repair data type inference, null handling, duplicate column names and deterministic schema identifiers; add synthetic fixtures for numeric/date/string/mixed columns.
- Pin/declare direct dependencies and supported Python/Node runtimes. Use a single app data root independent of CWD; make metadata updates atomic.
- Fix llama-cpp response handling, model path/configuration, prompt format and SQL extraction; add model health/status metadata and safe failure behavior.
- Move backend logic into ingestion, metadata, LLM, SQL policy and API modules without introducing services.

### P2 — usability / portfolio readiness

- Add dataset list/delete, CSV and multi-sheet UX, table pagination, chart selection, configurable API URL, transparent mock badge and accessible error/status text.
- Add structured logs with request IDs, health/readiness endpoints, Docker Compose, CI checks, setup guide, architecture and limitations.
- Add a public/synthetic evaluation corpus and a reproducible benchmark harness; report measurements only after running it.

## Security review summary

The current service has no authentication, broad CORS (`*` origins together with credentials), unrestricted upload buffering, no file size/row caps, no query timeout or result cap, and stores dataset metadata globally in a local JSON file. UUID identifiers are not an authorization policy. SQL validation is a regular expression and the SQLite engine opens the database without read-only mode or authorizer. The upload filename is not used as the stored path, which avoids direct filename traversal, but the file contents are not validated and data is written before parsing completes. Dataset samples and query results can disclose uploaded personal or confidential data. The model may be unavailable or fail silently, and prompt input is not treated as adversarial.

Use defense in depth described in `SECURITY_REVIEW.md`; until those controls are in place, run only as a local, single-user demonstration with synthetic data.

## Audit limitations and unresolved questions

- Is the ZIP byte-for-byte the same project as the available checkout? The archive itself could not be materialized, so compare contents or reattach an accessible local copy before final archive-specific sign-off.
- Which operating systems and Python versions must be supported? llama.cpp installation is platform-sensitive.
- Should datasets persist across container restarts, and what is the expected data retention/deletion policy?
- Is the intended audience a single local user, or should the project support authenticated multi-user access? This changes the identity/tenant design materially.
- Which local GGUF model, license, context window, quantization, and hardware are intended? The hard-coded model name suggests an Alpaca fine-tune but the actual model is absent.
- What maximum upload size, row count, query-result size, and latency are acceptable for portfolio demos?

## Audit acceptance

This audit records observed baseline source and static configuration and distinguishes unverified behavior. Implementation proceeded under the local single-user, synthetic-data, optional-model assumptions documented in the PRD. Backend execution, Docker and real-model performance remain unverified; see `IMPLEMENTATION_STATUS.md`.
