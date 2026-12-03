# Test Plan

## Goals

Verify ingestion correctness, dataset isolation, SQL read-only enforcement, transparent model/mock behavior, API error handling, frontend behavior and reproducible packaging. Tests use only synthetic data and do not require network, paid APIs, or a real local model.

## Test layers

| Layer | Coverage | Tools (proposed) |
|---|---|---|
| Backend unit | Cleaning/type inference, safe identifiers, metadata validation/atomic writes, SQL extraction, parser/policy decisions, response serialization | pytest; pandas fixtures; chosen SQL parser |
| Backend integration | Upload/list/schema/delete/query endpoints using temporary data root and SQLite DBs | FastAPI TestClient/httpx; pytest |
| Security regression | Malformed/oversized files, traversal, SQL writes, multi-statement, attach/pragma, runaway query, cross-dataset access, sensitive-data leaks | pytest adversarial fixtures |
| Frontend | Loading, errors, mode badge, empty results, table/chart/truncation and accessible labels | Vitest/React Testing Library (optional but recommended) |
| End to end | Upload synthetic CSV/XLSX, ask in explicit mock mode, verify SQL/results shown, delete dataset | Playwright; Compose or local services |
| Build/operations | Clean dependency install, frontend build, Docker health, volume persistence | GitHub Actions and local Compose smoke script |

## Required synthetic fixtures

- CSV with text, integer, decimal, missing values and quoted commas/newlines.
- Workbook with two populated sheets, one empty sheet, blank/duplicate/punctuation-only column labels, mixed types and numeric columns resembling dates (age, postal code, identifier).
- Invalid bytes renamed `.xlsx`, malformed workbook/CSV, encrypted or unsupported input if parser permits test fixture creation.
- SQL fixture with known aggregates, joins and edge cases (NULL, ties, empty results).
- Hostile names and prompt strings, with no personal or employer data.

## Test cases and expected outcomes

### Ingestion

- Accept allowed formats and preserve all non-empty columns.
- Reject unsupported extension and content mismatch with stable client error.
- Reject over-limit bytes/sheets/rows/columns and leave no catalog record or final DB.
- Ensure age/year/ZIP-like numeric fields are not silently converted into timestamps.
- Normalize column names deterministically, resolve collisions, and retain display labels.
- Preserve nulls without converting actual text `"None"` or `"nan"` into missing values unless policy says so.
- Recover from parser/write failure without orphaned final artifacts.
- Resolve storage paths correctly from different working directories.

### Query generation

- Mock mode is explicit, deterministic, and labels the result as mock; it does not suggest that the natural-language question was understood.
- Local adapter handles the actual llama-cpp completion response shape and extracts one statement.
- Empty, malformed, fenced, multi-query and invalid output return safe categorized failures.
- Local mode with missing model produces a visible model-unavailable result; no implicit mock switch.
- Prompt construction contains table/column metadata only and does not include sample cell values.

### SQL policy and execution

- Valid bounded SELECT, aggregate, join and approved CTE work.
- Reject INSERT/UPDATE/DELETE/REPLACE/CREATE/DROP/ALTER, transactions, ATTACH/DETACH, PRAGMA, extension loading and multiple statements.
- Reject references to another dataset, sqlite system internals unless explicitly required, and disallowed virtual tables/functions.
- Query connection is read-only; DB bytes/content remain unchanged after all attempts.
- Long recursive/expensive statements interrupt within tolerance; large results are capped and indicate truncation.
- Serialization handles NULL, timestamps, infinities and large integers safely.
- Error envelope excludes traceback, absolute path, uploaded value and secret.

### Dataset/API/frontend

- Dataset IDs must exist and be valid; unknown IDs return 404 without path disclosure.
- List/schema/query/delete operations enforce ownership if shared mode is implemented.
- Frontend sends configured API URL, displays status and mode, handles loading, timeout, empty and error states, and escapes values as text.
- Dataset delete is idempotent or has documented not-found behavior; associated files are removed only inside the data root.

## Commands (to finalize after dependency decisions)

Proposed stable commands:

```powershell
python -m pytest --cov=backend/app --cov-report=term-missing
cd frontend; npm ci; npm run lint; npm run build; npm test
docker compose up --build --wait
```

Do not claim these commands pass until run on a clean environment. Select and document whether frontend tests are required before setting a coverage threshold.

## Coverage and release gates

- Aim for meaningful coverage of ingestion, query policy, metadata and API error paths; choose a numerical minimum after the first valid baseline.
- Security tests for destructive SQL, dataset access and upload limits are release-blocking.
- Every bug fix adds a regression test.
- CI runs deterministic mock mode and synthetic fixtures; no network or model weights.
- End-to-end tests may be a separate workflow job, but failures must be visible.
- Release candidate requires clean install, lint, unit/integration tests, frontend build, Compose health/smoke check and repository secret/data review.
