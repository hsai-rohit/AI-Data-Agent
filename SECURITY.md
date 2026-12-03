# Security Notes

## Intended deployment boundary

This is a local, single-user portfolio demo. It has no authentication or multi-user ownership checks. Keep development bound to loopback and Compose publishes the web UI only at `127.0.0.1:8080`. Do not make it public or expose it to a shared network until authentication, ownership, rate limiting, deployment hardening and a security review are added.

## Implemented controls (source-level; runtime tests pending)

- Upload extension allowlist for CSV and `.xlsx`; byte cap while reading; UTF-8 CSV check; XLSX ZIP structure and expanded-size check; sheet/row/column caps.
- An ASGI request-body cap rejects oversized multipart requests before Starlette parses or spools the upload; upload concurrency is also limited.
- Generated UUID storage names; database paths derived from validated UUIDs under configured data root; no client path is accepted.
- Temporary database creation, integrity check, atomic move and atomic JSON metadata replacement; cleanup on import failure.
- No sample cell values in model context or API schema metadata by default.
- Local model only; no hosted LLM or cloud dependency in the application path.
- Explicit `AI_MODE=mock|local`; local model failure is visible instead of falling back to a fake answer.
- SQLGlot parsing allows one SELECT/CTE and rejects unapproved tables, write/administrative statements and functions.
- Read-only SQLite URI, `query_only`, SQLite authorizer, SQL/column/value limits, query deadline, result row/byte caps and bounded concurrency.
- Explicit CORS origins; wildcard origins are rejected; credentials are disabled.
- Stable API errors avoid tracebacks and full local paths; structured logs omit prompts and row contents.
- `.env`, data, metadata, databases and model files are excluded from Git/Docker build contexts.
- Container process runs as non-root; web binds to loopback; model mount is optional and read-only.

## Residual risks and limits

- Excel parser code runs in-process. File/row/column/expanded-size limits reduce exposure but do not provide OS-level parser isolation.
- Query controls need adversarial execution tests on the installed SQLGlot, Python and SQLite versions; the test suite could not run in the current environment.
- Model output can be semantically wrong even if it passes the SQL policy.
- Local users with filesystem access can read stored datasets; there is no encryption-at-rest feature.
- The JSON catalog is designed for one process. Do not start multiple API workers without replacing it with a transactional metadata store and concurrency-safe storage.
- The project does not claim a security certification or penetration-test result.

## Reporting

Do not include credentials, raw datasets or sensitive personal information in an issue. For a public portfolio, use synthetic data and remove local `.env`, database, metadata, upload, log, and model files before creating a release archive.
