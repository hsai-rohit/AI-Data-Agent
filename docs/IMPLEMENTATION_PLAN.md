# Implementation Roadmap

Estimates assume one developer familiar with Python and React, working part time with local hardware. They are planning estimates, not measured delivery times. Phases 1–4 are prerequisites for a credible demo; phases 5–7 make it reproducible and presentable; phase 8 creates evidence about model quality and performance.

## Phase 1 — Dependencies, configuration, file paths and data cleaning

- **Objectives:** Make installs predictable; remove current-working-directory assumptions; create safe, deterministic CSV/Excel ingestion and schema metadata.
- **Tasks:** Declare supported Python/Node versions; add missing direct dependencies; choose compatible NumPy/pandas/SQLAlchemy/FastAPI versions; document llama.cpp platform setup; centralize settings; use configured data root; add CSV and multi-sheet parsing; byte/sheet/row/column caps; fix numeric/date inference, null handling, duplicate normalized names; atomic DB/metadata creation and cleanup.
- **Files likely affected:** `requirements.txt` (or backend lock/pyproject), `backend/main.py` and new `backend/app/core/config.py`, `services/ingestion.py`, `services/catalog.py`, tests/fixtures, `.gitignore`, README.
- **Approach:** Refactor behavior behind services while retaining routes temporarily; preserve original column labels separately from safe SQLite identifiers; avoid destructive value coercion; do not store full uploads long-term by default.
- **Dependencies:** Confirm runtime OS/Python; decide default limits, source-file retention, and metadata store; resolve archive/check-in provenance.
- **Risks:** Type inference can change existing results; Excel parsers may load whole sheets; llama.cpp installation can be difficult on Windows; concurrent JSON writes can lose updates.
- **Acceptance:** CSV and multi-sheet Excel import work; duplicate/blank labels remain distinct; numeric IDs/ages remain numeric; invalid/oversized inputs fail with no partial visible dataset; paths work from arbitrary CWD.
- **Testing strategy:** Unit tests for cleaners/name collisions/type inference; API tests for CSV/XLSX/empty/malformed/oversized files; temp data root and atomic-failure checks.
- **Definition of done:** Clean install instructions succeed on declared platform(s); all ingestion tests pass; limits and behavior documented.
- **Effort:** 3–5 developer days.

## Phase 2 — LLM integration and reliable SQL generation

- **Objectives:** Make local generation configurable and make mock mode explicit and honest.
- **Tasks:** Add `AI_MODE=mock|local`; validate `MODEL_PATH`; correct llama-cpp response parsing; specify context/token/temperature/stop settings; define SQL-only output contract; extract one statement robustly; version prompt; return mode/model metadata; report model initialization/generation errors without silent fallback; support unavailable model status.
- **Files likely affected:** `backend/main.py`, new `services/sql_generation.py`, `core/config.py`, API schemas, `.env.example`, docs and tests.
- **Approach:** Inject a generator interface into query service. Mock implementation is deterministic and only used when explicitly configured. Local adapter gets schema names/types, not sample values. Treat question and labels as untrusted.
- **Dependencies:** Select model license, file path, quantization, supported hardware, context length and download procedure; do not check weights into Git.
- **Risks:** Model output quality varies by schema; CPU latency/memory may be high; prompt instructions do not prevent prompt injection.
- **Acceptance:** Unit tests prove expected llama response parsing; mode is explicit in API; local errors never silently become mock results; model output failing extraction returns a safe generation error.
- **Testing strategy:** Mocked llama adapter tests; contract tests for SELECT/CTE, fenced output, malformed output and empty response; optional manual smoke test with documented local model.
- **Definition of done:** Same input/mode yields deterministic test behavior; README explains model setup and no-model path.
- **Effort:** 2–4 developer days, excluding model download.

## Phase 3 — SQL security, validation and error handling

- **Objectives:** Enforce dataset-scoped, read-only, bounded query execution.
- **Tasks:** Parse SQL with a SQLite-compatible parser; allow one SELECT/approved read-only WITH statement; reject writes, multiple statements, disallowed functions/virtual tables and schema changes; connect via SQLite `mode=ro`; install an authorizer; set progress-handler deadline; add result row/column/serialized-byte limits; parameterize any application-owned values; standardize safe errors; never return stack traces or paths.
- **Files likely affected:** `services/sql_policy.py`, `storage/sqlite.py`, query route/schemas, tests and security docs.
- **Approach:** Use both static parsing and SQLite-level controls. The authorizer runs at SQLite execution time; a timeout handler interrupts expensive statements. Container limits complement application controls.
- **Dependencies:** Choose and review SQL parser; determine approved SQLite functions and limits; decide query timeout and response cap defaults.
- **Risks:** SQL dialect parser may diverge from SQLite; overly broad function bans reduce usability; result caps can truncate expected answer.
- **Acceptance:** Destructive/multi-statement/attach/pragma and out-of-scope DB access are rejected; benign aggregate/join queries pass; long recursive/cross-join queries stop within a documented tolerance; DB file hash/content is unchanged by queries.
- **Testing strategy:** Adversarial SQL corpus and API tests using disposable SQLite files; assert no writes; fuzz parser boundary cases as time permits.
- **Definition of done:** Security negative tests pass and controls are documented as defense in depth, not a formal security certification.
- **Effort:** 3–5 developer days.

## Phase 4 — Unit, integration and end-to-end testing

- **Objectives:** Create reproducible evidence for backend behavior and user flow.
- **Tasks:** Pytest fixtures with temporary storage; unit tests for cleaning, metadata, prompt construction and SQL policy; FastAPI integration tests; frontend component tests for error/loading/results where beneficial; Playwright smoke test for upload/query in explicit mock mode; coverage configuration and minimum threshold selected after baseline.
- **Files likely affected:** `backend/tests/`, `frontend` test config/dependencies and `src`, `pytest.ini`/`pyproject.toml`, CI workflow later.
- **Approach:** All CI tests use synthetic datasets and mock mode; no network, real model, personal data or paid service. E2E may be a small separate job if browser install cost is high.
- **Dependencies:** Phases 1–3 APIs stabilized; select test libraries and maintainable coverage target.
- **Risks:** E2E flakes and binary Excel fixtures; misleading coverage percentage if critical paths are not tested.
- **Acceptance:** CI-relevant tests pass from a clean install; negative security tests exist; report test count and coverage from actual run only.
- **Testing strategy:** Unit + API integration + one end-to-end flow; branch coverage for validation/error paths.
- **Definition of done:** One command runs backend checks; one command runs frontend lint/build/tests; README lists commands.
- **Effort:** 3–5 developer days.

## Phase 5 — Docker and Docker Compose

- **Objectives:** Run a local demo reproducibly without cloud services.
- **Tasks:** Backend and frontend build/runtime Dockerfiles; Compose; persistent data volume; healthchecks; non-root user; read-only root filesystem where practical; no GGUF in image; environment example; safe port binding; deployment troubleshooting.
- **Files likely affected:** `Dockerfile` or `docker/backend.Dockerfile`, `frontend/Dockerfile`, `compose.yaml`, `.dockerignore`, docs.
- **Approach:** Start with two containers only if frontend static serving/proxy separation is useful; otherwise serve built static UI from a small proxy container. Keep backend as one process and data volume explicit.
- **Dependencies:** Phases 1–4; choose same-origin reverse proxy vs CORS; ensure local Docker environment available.
- **Risks:** Native llama-cpp wheels and CPU architecture differences; file permissions on mounted volumes; accidental model/data inclusion in build context.
- **Acceptance:** Fresh Compose build starts; health checks become healthy; demo data survives restart; mock query completes; model can be optional mounted read-only.
- **Testing strategy:** Build from clean checkout; run health and API smoke checks; inspect image contents and user/volume permissions.
- **Definition of done:** Documented Compose command works without paid credentials and data persists only in named/local volume.
- **Effort:** 2–4 developer days.

## Phase 6 — GitHub Actions CI/CD

- **Objectives:** Automatically verify source quality on pull requests and main branch.
- **Tasks:** Backend setup/cache/lint/type checks/tests; frontend `npm ci`, lint, build and tests; supported Python/Node matrix if justified; dependency audit reporting; artifact retention only for build/test outputs; branch protection guidance. Deploy workflow is optional and must not publish personal data.
- **Files likely affected:** `.github/workflows/ci.yml`, backend/frontend config, dependency locks, README.
- **Approach:** CI uses no secrets and mock mode. Pin actions to immutable SHAs for higher supply-chain assurance when practical; otherwise document update policy. Separate optional release/deploy job from validation.
- **Dependencies:** Stable dependency locks and commands from phases 1–5.
- **Risks:** llama-cpp native compilation cost; flaky dependency advisories; unsupported OS matrix increases maintenance.
- **Acceptance:** PR workflow runs tests, lint and frontend build; failure blocks merge; no credentials required.
- **Testing strategy:** Validate workflow on branch and inspect logs/artifacts for data leakage.
- **Definition of done:** Status badge/report reflects actual workflow and successful run; no invented CI status in docs.
- **Effort:** 1–2 developer days.

## Phase 7 — Documentation and GitHub portfolio preparation

- **Objectives:** Make project understandable, runnable, and honest to reviewers.
- **Tasks:** README architecture/demo screenshots; setup and Docker steps; sample synthetic dataset; API examples; configuration table; mock vs local model; security assumptions; known limitations; test commands; evaluation instructions; license and third-party model notices; clean `.gitignore`; tracked source inventory; issue/roadmap cleanup.
- **Files likely affected:** `README.md`, `docs/`, `.gitignore`, `LICENSE`, `.env.example`, example synthetic data, screenshots.
- **Approach:** Demonstrate with synthetic data; never use Sigmoid or other employer confidential material. Keep screenshots free of personal/company data and secrets.
- **Dependencies:** Prior phases’ behavior and actual test/evaluation outputs.
- **Risks:** Documentation drifting from code; accidentally publishing uploaded data, model weights, credentials, or generated DBs.
- **Acceptance:** New user can follow documented path; links and commands checked; repository contains only intended source/fixtures; all claims reference observed evidence.
- **Testing strategy:** Follow README from a clean clone/environment; run documented commands; review `git status` and archive contents before publishing.
- **Definition of done:** Portfolio README accurately explains system, safety boundaries, local model setup and limitations.
- **Effort:** 2–3 developer days.

## Phase 8 — Text-to-SQL evaluation and performance benchmarking

- **Objectives:** Measure semantic correctness, SQL validity, safety, latency and ingestion cost reproducibly.
- **Tasks:** Create versioned synthetic/public dataset fixtures; manually verify question-to-result gold answers; record dataset/schema/prompt/model/runtime versions; build runner; score execution equivalence; record unsafe rejection and failure categories; benchmark uploads and query latency with warm/cold runs and resource metadata; publish raw result artifacts and summary.
- **Files likely affected:** `evaluation/`, benchmark scripts, dataset/license notes, `EVALUATION_PLAN.md`, optional report generator.
- **Approach:** Separate deterministic mock and actual model evaluations. Use multiple SQL/result-equivalent forms where possible; compare outputs rather than SQL text. Never infer performance results until measured.
- **Dependencies:** Phases 1–4; a chosen local model and hardware for model benchmarks; legal reuse terms for public datasets.
- **Risks:** Small dataset overstates generality; ambiguous questions make labels subjective; model updates invalidate comparisons; performance varies by machine/cache.
- **Acceptance:** One command reruns a fixed benchmark; expected answers reviewed; metrics define denominators and exclusions; results include run metadata and raw per-case outcomes.
- **Testing strategy:** Self-tests for evaluator with known correct/incorrect SQL; rerun on clean setup; review reproducibility and metric calculations.
- **Definition of done:** Publish measured results with limitations, or publish harness only while clearly stating no benchmark has been run.
- **Effort:** 3–6 developer days, excluding repeated model runs.

## Recommended sequencing and gates

1. Confirm the attached archive matches the checkout and decide local single-user versus shared access.
2. Complete Phase 1 and establish tests before replacing current code paths.
3. Complete Phase 2 and Phase 3 before accepting arbitrary prompts against uploaded datasets.
4. Establish Phase 4 before claiming reliability; then containerize and automate CI.
5. Document only completed behavior; run Phase 8 after a model and hardware are fixed.

**Total planning range:** approximately 19–34 developer days, plus model download/inference time and environment setup. This is a scope estimate, not a completion commitment.
