# AI Data Agent | Resume and Interview Guide

## Resume versions

**Title:** AI Data Agent — Local Analytics Assistant

**Stack:** Python 3.12, FastAPI, pandas, openpyxl, SQLAlchemy, SQLite, SQLGlot, React, Vite, Chart.js, pytest, Docker Compose, and GitHub Actions workflow configuration.

### Three bullets

- Built a local analytics application that imports CSV and multi-sheet XLSX into SQLite and serves dataset schemas and tabular results through FastAPI and React.
- Implemented layered SQL controls using SQLGlot, SQLite read-only connections and authorizer checks, query deadlines, and result caps.
- Verified 31 backend tests at 77% coverage, six frontend tests, and Docker workflows for upload, mock query, restart persistence, and deletion.

### Five bullets

- Developed a FastAPI dataset API and React interface for uploading, inspecting, querying, and deleting datasets.
- Implemented CSV and multi-sheet workbook ingestion with deterministic SQL identifiers, local metadata, and per-dataset SQLite files.
- Restricted generated SQL with parser validation, SQLite runtime authorization, read-only connections, and execution limits.
- Verified 31 Python tests and six frontend tests, linted both stacks, and built the frontend from an audited npm lockfile.
- Packaged the API and frontend with Docker Compose and verified synthetic CSV/XLSX workflows and data persistence across an API restart.

### LaTeX

```latex
\textbf{AI Data Agent -- Local Analytics Assistant} \\
\textit{Python, FastAPI, SQLite, React, Docker Compose}
\begin{itemize}
  \item Built CSV and multi-sheet Excel ingestion and a dataset query API.
  \item Enforced SQL parsing, read-only SQLite access, and bounded execution.
  \item Verified 31 backend tests, six frontend tests, and Docker persistence.
\end{itemize}
```

**GitHub description:** Local analytics assistant for CSV and Excel with FastAPI, React, bounded SQLite queries, explicit mock mode, and an optional GGUF adapter.

## Two-minute walkthrough

I built this project to make spreadsheet data easier to inspect without sending it to a hosted analytics service. The React UI sends a file to FastAPI. The ingestion code validates and parses it, generates stable SQL identifiers, and writes each populated sheet to a table in a dataset-specific SQLite file. A catalog maps the dataset ID to its schema and storage.

For queries, mock mode supports a preview and demonstrates the full request path without a model. The optional GGUF adapter accepts schema and question text and returns candidate SQL. I treat candidate SQL as untrusted. SQLGlot checks the statement, then SQLite opens the dataset read-only and applies an authorizer, deadline, and result limits. The API returns SQL and rows so a user can inspect what actually ran.

I kept the backend in one deployable process because the target is one local user. Docker Compose packages that process and an Nginx frontend, with a named volume for persistence. I verified CSV and XLSX uploads, query results, persistence across a restart, and deletion over HTTP. The current evidence covers deterministic mock behavior. Real model output quality and public multi-user deployment remain outside that evidence.

## Interview questions

| Question | Suggested answer |
|---|---|
| 1. What problem does it solve? | It turns spreadsheet files into local datasets that a user can inspect and query. |
| 2. How do the parts connect? | React calls Nginx on one origin. Nginx serves the UI and proxies API calls to FastAPI, which resolves dataset metadata and SQLite storage. |
| 3. What does FastAPI provide? | Routing, request validation, JSON responses and OpenAPI metadata. |
| 4. Why REST endpoints? | A client can list, create, inspect and delete datasets using stable URLs and standard HTTP methods. |
| 5. Why SQLite? | It needs no separate server and fits the single-user workload. Concurrent writes and shared deployments would change the trade-off. |
| 6. Why use per-dataset files? | They simplify scope and lifecycle. A UUID still provides no user authorization. |
| 7. What does SQLAlchemy do here? | It provides database tooling for persistence. The query policy also uses SQLite controls directly. |
| 8. Why pandas and openpyxl? | They provide tabular processing and workbook parsing without writing a parser from scratch. |
| 9. What happens to labels? | The application distinguishes user-facing labels from identifiers needed to build SQL tables. |
| 10. How does a workbook map to tables? | Populated sheets become separate tables under the same dataset ID. |
| 11. Why keep a catalog? | It maps IDs to dataset metadata and lets the UI list and inspect datasets. |
| 12. What can mock mode do? | It issues a deterministic preview query and reports a clear error for unsupported analytical questions. |
| 13. What is GGUF? | A model file format used by llama.cpp runtimes. A compatible model is required for real inference. |
| 14. What is inference? | Running a trained model to generate tokens from an input prompt. |
| 15. What does text-to-SQL produce? | Candidate SQL based on a question and schema. The result can be logically wrong even when the SQL is valid. |
| 16. What is prompt injection? | Untrusted input attempts to act as instructions. The executor must enforce policy independently of the prompt. |
| 17. Why parse SQL? | The parser exposes statement structure so the policy can reject unsupported operations and references. |
| 18. Why open SQLite read-only? | It enforces a database constraint below application validation. |
| 19. What does an authorizer do? | SQLite calls it before certain operations so the app can deny unauthorized access at execution time. |
| 20. Why apply a deadline? | Read-only queries can still consume excessive CPU. A progress handler can interrupt them. |
| 21. Why cap results? | It bounds materialization and response size. The interface must communicate truncation. |
| 22. What is the upload threat model? | Untrusted inputs can be malformed or expensive to parse. Format checks, size limits and cleanup reduce those risks. |
| 23. What do tests prove? | The tested fixtures and assertions passed in the observed environment. Coverage describes code exercised. |
| 24. Why run npm ci? | It installs from the lockfile and detects manifest/lockfile inconsistency. |
| 25. What does an audit check? | It compares dependency versions with known advisories. It cannot prove that the app is vulnerability-free. |
| 26. Why Compose? | It defines the local API, web server, network, health checks and data volume together. |
| 27. What persists across a restart? | Datasets in the named volume. Both synthetic uploads were readable after an API restart. |
| 28. What does CI verify? | The workflow defines test, lint, audit and build jobs. A remote run is still pending. |
| 29. What would observability track? | Health and request outcomes, duration and IDs are useful. Prompts and dataset contents should stay out of logs. |
| 30. How would you measure model quality? | Compare result rows with independently checked expected results across a versioned corpus, recording model hash, settings and failures. |

## Decisions and evidence

A modular monolith keeps deployment and debugging simple. A separate worker could later isolate resource-intensive parsing or inference at the cost of queueing and operational complexity. SQLite makes local storage easy, while a server database and authenticated ownership would be necessary design considerations for multi-user operation. The SQL restrictions reduce the query surface and also limit query expressiveness.

The latest local checks passed 31 backend tests at 77% coverage and six frontend tests. Five supplied unsafe SQL cases were rejected and the database hash stayed unchanged. The Compose smoke test confirmed upload, schema, mock results, persistence and deletion. These results demonstrate API development, data ingestion, regression testing, dependency maintenance and container verification. Real model accuracy and remote CI results are pending.
