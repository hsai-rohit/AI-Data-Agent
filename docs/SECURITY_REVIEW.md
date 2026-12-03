# Security Review

**Scope:** Static review of the available checkout. No penetration test was run. These are design findings and required controls, not a certification or proof of security.

## Current exposure

The API has no authentication or ownership policy. Dataset UUIDs reduce accidental guessing but do not authorize access. CORS permits all origins and credentials. Upload bytes are buffered without caps. File content is parsed without signature/type policy. The SQL guard is keyword-based and execution opens SQLite without read-only mode, authorizer, deadline, or output cap. All rows are loaded in memory. Metadata and storage paths depend on process CWD. Dataset samples and query outputs can disclose sensitive content. Model generation can silently fall back to mock behavior.

Until controls are implemented, bind to loopback, use synthetic data, and do not expose the service to a shared or public network.

## Defense-in-depth controls

| Threat | Required controls | Verification evidence |
|---|---|---|
| SQL injection / model-produced SQL | Treat model SQL as hostile. Parse with a dialect-aware parser; allow one statement and approved SELECT/CTE only; reject DDL/DML, transaction control, ATTACH/DETACH, PRAGMA, extension loading and disallowed virtual tables/functions. Do not interpolate user values into application queries. | Adversarial SQL corpus covers comments, quoted identifiers, string literals, CTEs, multiple statements, Unicode/whitespace and parser failures. |
| Destructive SQL | Open database using SQLite URI `mode=ro`; install `sqlite3_set_authorizer` equivalent on every connection; use allowlist of read operations; prevent schema/temp writes; verify DB hash/integrity is unchanged. | Negative tests prove write/attach/pragma/temp-object operations fail and data remains unchanged. |
| Unauthorized dataset access | For local-only mode, bind to loopback and state single-user assumption. For shared mode, authenticate every request and authorize dataset ownership on list/schema/query/delete; never trust a client-supplied path. Add rate and quota limits. | Cross-user tests: user A cannot list, query, inspect or delete user B's dataset. |
| Prompt injection via question or uploaded file | Keep schema/table/column content clearly delimited and escaped; send no cell values by default; treat user prompt and labels as untrusted; use structured generation output; validate generated SQL independently; never grant tools or filesystem/network access to the LLM. | Tests with hostile questions, sheet names and column labels still result only in policy-checked SQL or safe rejection. |
| Malicious file uploads | Allowlist formats; validate extension and file signature/parser; reject encrypted/unsupported formats; parse in constrained process/container if feasible; do not execute macros; generate server-side filenames; isolate temporary storage; antivirus scanning optional for remote deployments. | Fixtures for renamed files, malformed archives, huge decompression ratios, encrypted workbooks, formula cells and corrupt input. |
| File size / parser exhaustion | Stream upload and enforce max bytes during read; cap workbook sheet count, rows, columns, cell text, decompressed archive size, parsing time and concurrent imports. Apply CPU/memory/container limits. | Boundary tests immediately below/above limits and load test of concurrent imports. |
| Path traversal / symlink | Ignore client path for storage; use UUID names; canonicalize resolved paths and confirm they remain below configured data root before read/delete; reject symlinked dataset files where supported. | Tests with `../`, absolute paths, symlinks and malformed IDs cannot access outside root. |
| Sensitive data exposure | No sample cell values by default; cap and redact errors; avoid logging prompts, row data, auth headers and full paths; define retention and delete behavior; use synthetic portfolio fixtures; avoid employer data and secrets. | Log inspection and API response tests ensure no row values/path leakage in errors or default logs. |
| Resource exhaustion through SQL | Install SQLite progress handler/deadline; interrupt queries; cap result rows, columns, serialized bytes, chart points and concurrent queries; set SQLite limits and OS/container CPU/RAM. Avoid materializing unbounded result frames. | Timing-boundary and oversized-output tests; measure actual tolerances on declared environment. |
| CORS / browser access | Use explicit configured origins; do not combine wildcard origins with credentials; disable credentials if cookie auth is absent; set allowed methods/headers narrowly. Prefer same-origin reverse proxy in Compose. | Preflight tests reject unapproved origins. |
| Secrets | No secrets required for local mode. Keep `.env` ignored; commit `.env.example` without values; use GitHub Actions secrets only if a later deployment needs them; rotate exposed credentials. Never place model/API tokens in frontend variables. | Secret scanning and repository review; CI has no secret for test job. |
| Dataset isolation | Create a per-dataset database, map opaque ID to trusted metadata, and only connect to resolved path for that ID. Never let SQL select another DB. In multi-user mode, ownership is checked before storage resolution. | Query attempts to read another DB/table and cross-tenant requests fail. |
| Metadata corruption / race | Atomic write via temp+replace; locking for current single-process design; validate schema/version when loading; recover safely from corrupt metadata. Move to transactional metadata store if multiple workers are needed. | Crash-injection and simultaneous upload tests preserve valid metadata. |
| Dependency/supply chain | Pin direct dependencies and lock transitive versions; update policy; scan dependencies; build from clean lock files; avoid unreviewed install scripts and model binaries. | CI dependency scan report and reproducible install/build logs. |

## SQL execution policy details

The lexical keyword filter in `backend/main.py` must not be considered a security boundary. Keywords may appear in safe identifiers or literals, and lexical checks do not express SQLite's runtime permissions. The execution boundary should combine:

1. A parser that confirms exactly one statement and a permitted query AST.
2. A read-only SQLite URI (`mode=ro`, immutable where appropriate) to prevent writes even if validation fails.
3. A SQLite authorizer denying writes, schema changes, attachment, pragma changes, extension loading and unapproved functions/tables.
4. A progress handler that interrupts after a configured deadline, plus SQLite limits and result caps.
5. An OS/container memory and CPU ceiling.

Allow only needed SELECT and CTE constructs. Review recursive CTEs, expensive functions, virtual tables, user-defined functions and SQLite extensions explicitly. Keep policy tests close to execution implementation.

## Safe defaults

- Host binding: `127.0.0.1` for local mode.
- `AI_MODE=mock` only when explicitly chosen; mock mode clearly identified.
- CORS: no wildcard with credentials; localhost origins configured per UI origin.
- Upload: conservative configurable cap; temporary file under app data root; generated filename; no macro execution.
- Model: local file path mounted read-only; no model weights in Git or image.
- Logs: request ID, operation, result category, duration and counts; no prompt or rows.
- Data: synthetic demo set; explicit delete control; documented local retention.

## Residual risks

Python/pandas Excel parsing has nontrivial memory and parser attack surface. SQLite query deadlines are cooperative and do not replace process isolation. An authenticated service still needs CSRF/session protections if cookie-based auth is introduced. Local model output can be wrong even when SQL is safe. No architecture document alone proves these controls work; implementation and adversarial testing are required.

## Implementation follow-up (2026-12-03)

The implementation now includes SQLGlot query parsing, selected-dataset table allowlisting, SQLite read-only mode/authorizer, query and response limits, explicit CORS, upload limits, safe error envelopes, structured logs, and loopback-only Compose publishing. Regression tests have been added. These are source-level controls only: the backend test suite and Docker build could not be run in this environment because required dependencies were unavailable and package-index access failed. Complete the checks in `IMPLEMENTATION_STATUS.md` before relying on these controls.
