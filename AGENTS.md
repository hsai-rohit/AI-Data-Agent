# Coding Agent Guidance

## Project goal

Maintain AI Data Agent as a secure, local-first, portfolio-sized analytics application using Python, FastAPI, React/Vite, SQLite, SQLAlchemy, pandas/NumPy, and optional llama-cpp-python. Prefer a modular monolith. Read `docs/PROJECT_AUDIT.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY_REVIEW.md`, and `docs/IMPLEMENTATION_PLAN.md` before making architectural changes.

## Current-state accuracy

- Treat the audit as a static review of the available checkout; verify current files before relying on its findings.
- Do not claim functionality, tests, CI, deployment, security guarantees, performance or model accuracy unless it has been implemented and verified.
- The current SQL keyword filter is not a security boundary. The current mock fallback is implicit and the current llama response parsing is suspect; do not build on them as verified behavior.
- Preserve existing useful behavior unless a planned change and tests cover the replacement.

## Implementation workflow

1. Inspect relevant source and current Git status before editing. Keep unrelated user changes intact.
2. Follow the phases in `docs/IMPLEMENTATION_PLAN.md`; do not begin a broad rewrite when a narrow modular change is sufficient.
3. Make behavior changes in small steps and add regression tests for each bug fix.
4. Keep backend paths independent of the process working directory. Resolve file paths beneath configured storage and validate canonical paths before file operations.
5. Keep secrets, uploads, SQLite files, model weights and private datasets out of Git. Use synthetic fixtures only.
6. Update docs when configuration, API behavior, limits, security boundaries or user commands change.
7. Run relevant tests/lint/build when asked to verify or when required by a requested implementation task; report exact commands and outcomes. Never report a test as passing without running it.

## Security and privacy rules

- Treat user questions, uploaded files, sheet names, column labels, model output and SQL as untrusted input.
- Never rely on prompt instructions or keyword filtering to secure SQL. Use parsed statement validation, SQLite read-only connections, an authorizer, deadlines and result caps.
- A UUID is not authorization. If shared access is introduced, check authenticated ownership on every dataset operation.
- Do not log prompt content, cell values, returned rows, credentials or full local paths by default.
- Do not send uploaded data to hosted services. Local inference is the default architecture; any external processing requires explicit product approval and documentation.
- Keep CORS origins explicit. Do not enable wildcard origins together with credentials.
- Enforce upload/parse/query resource limits and clean temporary files on every failure path.

## Data correctness

- Preserve source labels and values; store sanitized identifiers separately.
- Never infer dates merely because values can be parsed as timestamps. Protect ages, years, postal codes and identifiers from lossy coercion.
- Resolve blank and duplicate column names deterministically without dropping source columns.
- Handle null, NaN, NaT, infinities, timestamps and large integer values explicitly when serializing JSON.
- Make dataset creation/deletion atomic or recoverable and cover failure paths with tests.

## Dependencies and runtime

- Declare direct imports as direct dependencies and maintain a reproducible lock/resolution strategy.
- Do not add a dependency without explaining why and checking supported Python/Node versions.
- Keep GGUF files outside source control and Docker build context. Document model name, license, hash and runtime settings without redistributing weights.
- `AI_MODE=mock|local` must be explicit; do not silently switch to mock after a local-model error.

## API and UI conventions

- Use typed request/response schemas and stable error categories; do not return traceback or filesystem internals.
- Cap query output and communicate truncation.
- Frontend renders uploaded/result values as text and displays loading, empty, error and mode states accessibly.
- Keep API base URL configurable; do not hard-code `127.0.0.1:8000` into production source.

## Scope and decisions

- Keep the first release single-user and local unless requirements explicitly call for shared access.
- Avoid microservices, cloud dependencies, paid APIs and speculative observability stacks.
- Optional enhancements are listed in `docs/PRD.md`; prioritize mandatory safety, correctness, tests and documentation first.
- If a decision materially changes data retention, authentication, exposure to networks, model licensing or deletion behavior, surface the assumption and seek the user's direction before implementing that dependent choice.
