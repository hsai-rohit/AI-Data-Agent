# Deployment Plan

## Target

Reproducible local deployment with Docker Compose, synthetic demo data, optional read-only local GGUF mount, and persistent application data. No paid cloud service is required. Initial deployment is for one trusted user on loopback only.

## Local development

1. Install the documented supported Python and Node versions.
2. Create the Python virtual environment and install the backend lock/dependencies.
3. Run backend and frontend in separate terminals with explicit dev settings and localhost-only CORS.
4. Set `AI_MODE=mock` for the first run; use only synthetic data.
5. Use `MODEL_PATH` only for a locally downloaded model whose license and hardware requirements are understood.

Exact commands will be added after runtime/dependency choices are implemented and verified; current commands are not yet established.

## Docker Compose target

- **API container:** Python/FastAPI, non-root user, health check, configured `DATA_DIR`, writable data volume only, no secrets by default.
- **UI/reverse proxy container:** Vite production build served statically; proxy `/api` to backend so browser uses same origin. If separate CORS is retained, configure exact origins.
- **Data volume:** local named volume or explicit bind mount for SQLite DBs/metadata. Back up or delete this volume intentionally.
- **Model mount:** optional read-only host mount, never included in image; mock mode needs no model.
- **Network:** internal Compose network; publish UI/API to `127.0.0.1` by default.
- **Resources:** document memory/CPU caps; select values after profiling the chosen parser and model. Do not promise a model fits by file size alone.

## Configuration and secrets

Provide `.env.example` with non-secret settings only: `APP_ENV`, `AI_MODE`, `DATA_DIR`, `MODEL_PATH`, `CORS_ORIGINS`, upload/query limits, and log level. Keep actual `.env` ignored. Local mode requires no API token. Any future deployment secret is injected at runtime and never baked into image or frontend bundle.

## CI/CD

GitHub Actions initially validates on pull requests and pushes: dependency install, backend lint/tests, frontend `npm ci`, lint/build/tests, optional Docker build. It does not publish or deploy. A later release workflow can build and publish versioned images only after the user explicitly chooses a registry and release policy. Deployment is out of initial scope.

## Operational checks

- Liveness endpoint checks process health.
- Readiness checks storage/configuration but should not fail just because optional model is absent in mock mode.
- Startup rejects invalid paths, limits and AI mode.
- Logs expose request ID, operation, duration and safe outcome category.
- Ensure volume permissions and free space; SQLite DB/metadata backups are local operator responsibility until backup/restore is implemented.

## Rollback and data

Application image rollback should preserve the data volume, but schema compatibility must be documented before metadata migrations. Back up the volume before upgrade; never auto-delete user data as a rollback step. Dataset deletion should be explicit and tested. Do not include uploaded data or model weights in a deployment artifact.

## Deployment acceptance checklist

- Clean Compose build succeeds with no model and no cloud credentials.
- Containers run as non-root where supported; UI/API binds only to loopback by default.
- Health checks pass; mock upload/query/delete smoke flow succeeds.
- Data survives restart and can be explicitly deleted.
- Model mount is read-only and optional.
- Image inspection shows no `.env`, user data, GGUF weights or development secrets.
- README reflects commands actually verified on supported platform.

## Implementation follow-up

Dockerfiles, Compose configuration, health checks and a model-mount overlay now exist. The documented commands are in `DEPLOYMENT.md`. No image build or Compose smoke run has been completed in the current environment; treat deployment as implemented in source and unverified until recorded in `IMPLEMENTATION_STATUS.md`.
