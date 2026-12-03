# Product Requirements — AI Data Agent

## Product summary

AI Data Agent is a local-first analytics assistant. A user uploads a CSV or Excel workbook, reviews detected sheets and columns, asks a question in plain language, and receives a read-only tabular answer with an optional chart. A local GGUF model can translate questions into SQLite queries; explicit mock mode supports deterministic development when no model is installed.

## Users and goals

- **Portfolio reviewer / analyst:** understand the demo quickly, load a sample dataset, ask a question, and see transparent SQL and results.
- **Developer:** run the application locally, test it without a paid service or model, and reproduce CI and container builds.
- **Local dataset owner:** keep uploaded data local, control dataset deletion, and avoid accidental exposure through logs or samples.

## Scope principles

- Preserve Python, FastAPI, React/Vite, SQLite, SQLAlchemy, pandas/NumPy, and optional llama-cpp-python.
- Keep one deployable application; do not split into microservices or require a cloud account.
- Treat generated SQL and uploaded content as untrusted.
- Clearly identify mock results and model failures; never imply that a fallback answered the question.
- Do not claim privacy, security, model accuracy, or performance beyond tested evidence.

## Mandatory requirements (MUST)

### Ingestion and datasets

1. Accept `.csv`, `.xlsx`, and `.xls` only when the corresponding parser is installed and supported. Reject all other types with a useful error.
2. Support multiple sheets for Excel; represent each non-empty sheet as a distinct logical table. CSV creates one logical table.
3. Enforce configurable byte, sheet, row, column, and processing limits before committing data. Defaults must be documented and safe for a laptop demo.
4. Clean column labels deterministically, preserve original labels in metadata, resolve duplicate/blank names without losing columns, and avoid guessing dates from ordinary numeric values.
5. Persist datasets under a configured data root, independent of working directory. A failed import must not leave a visible partial dataset.
6. Provide dataset list, schema/detail, and delete operations. Deletion removes DB and related files safely; missing or corrupt artifacts produce explicit errors.

### Query and results

7. Provide local-model and explicit `mock` modes. Mock mode returns a deterministic query only for a documented test/demo behavior and is visibly labeled in API/UI.
8. Supply the model only necessary schema metadata and the current question. Do not include sample cell contents by default. Validate model output before execution.
9. Execute exactly one read-only SQLite query against only the selected dataset, under a statement deadline and output-size limits. Display the executed SQL, result columns/rows, and mode.
10. Return useful, non-sensitive errors with stable categories (validation, ingestion, model unavailable, SQL rejected, execution limit, internal error). Do not leak stack traces, full file paths, SQL parameters containing sensitive data, or raw uploaded contents.
11. Render results safely as text; cap rows and provide truncation/pagination metadata. Provide an appropriate chart only when the result shape and value types support it.

### Quality and operation

12. Provide deterministic unit and API integration tests; CI runs lint, tests, and frontend build using documented supported runtimes.
13. Provide Docker Compose for a local demo with persistent local data volume, health checks, non-root runtime where feasible, and no mandatory paid cloud service.
14. Provide structured logs with request IDs and operational events while avoiding row values, prompts, or sensitive SQL details by default.
15. Document setup, configuration, APIs, supported formats, mock/model modes, limitations, security assumptions, deletion, tests, Docker, and evaluation.

## Optional enhancements (SHOULD / MAY)

- Query history stored locally, editable chart types, export results to CSV, dataset preview pagination, and user-selectable sample rows.
- Better type inference with user overrides and profiling warnings.
- Model adapters for another local inference runtime; prompt versioning and model metadata capture.
- Authenticated multi-user mode, dataset ownership, quotas, and per-tenant storage if remote/shared deployment becomes a requirement.
- OpenTelemetry or Prometheus metrics after basic structured logging is stable.
- Semantic evaluation set expansion, model comparison, and latency/memory profiling across devices.
- XLS support only if legacy format support proves necessary; it adds a parser dependency and operational burden.

## User stories and acceptance criteria

| Story | Acceptance criteria |
|---|---|
| Upload a CSV | Valid CSV is stored as one dataset/table; malformed/oversized files fail with a clear error and leave no partial dataset. |
| Upload a workbook | Every non-empty sheet appears in schema metadata; empty sheets are reported/skipped consistently; normalized names are unique and stable. |
| Ask a question in mock mode | The response says `mode=mock`; behavior matches documented deterministic mock semantics and does not claim the question was interpreted. |
| Ask a question with a local model | Model status is visible; a valid generated SELECT can run; invalid/unsafe output is rejected without fallback or side effects. |
| Inspect results | SQL, columns, capped rows, truncation state, and optional chart are returned; frontend handles empty/error/loading states accessibly. |
| Delete a dataset | Dataset is no longer listed or queryable; associated files are removed within the configured data root; attempts to delete outside root are rejected. |
| Reproduce a demo | A developer can follow README commands or Compose steps using synthetic data without a cloud credential. |
| Review quality | CI runs backend tests, frontend lint/build, and security-oriented negative tests; results are visible in GitHub Actions. |

## Non-functional requirements

- **Safety:** SQL execution is read-only at SQLite connection and authorizer levels, not merely based on text matching.
- **Privacy:** local-first defaults, no data upload to third parties, and no sample values in LLM prompt or logs by default.
- **Reliability:** atomic metadata writes and dataset creation; recoverable errors; deterministic tests.
- **Performance:** do not promise numeric latency targets until measured on declared hardware and model. Use configurable limits and benchmark them.
- **Maintainability:** modular monolith, typed request/response models, centralized settings and error mapping.
- **Accessibility:** keyboard-usable inputs, labels, visible status/error messages and semantic table markup.

## Out of scope for initial portfolio release

Cloud-hosted multi-tenant SaaS, user management, paid hosted LLM APIs, distributed workers, advanced BI dashboards, arbitrary database connectors, writes/updates to user data, and claims of production security certification.

## Assumptions and decisions to confirm

Initial recommendation: single-user local demo; SQLite databases on a mounted local data directory; no authentication because the service is not network-exposed; conservative documented upload and result limits; no raw cell values sent to the model. If remote/shared access is required, authentication and ownership controls become mandatory before deployment.
