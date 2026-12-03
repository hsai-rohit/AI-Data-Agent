# Changelog

## Unreleased — 2026-12-03

- Replaced the prototype API flow with a modular backend package and project-root-relative configuration.
- Added bounded CSV and multi-sheet XLSX ingestion, unique column identifiers, schema metadata, per-dataset SQLite files and dataset list/delete APIs.
- Added explicit limited mock mode and configurable lazy llama.cpp GGUF inference with corrected completion parsing.
- Added SQLGlot validation, dataset table allowlisting, read-only SQLite execution, an authorizer, query/result bounds and structured error handling.
- Reworked the React UI for dataset selection, schema display, query status, result tables and optional charts.
- Added backend tests, frontend helper tests, Docker Compose, CI workflow, evaluation harness and project documentation.
- Verified frontend tests (6 passed), frontend lint, frontend production build, and Python syntax compilation in the available workspace.
- Backend tests, Docker build and real-model benchmark remain pending because required packages/model are unavailable in the current execution environment.
