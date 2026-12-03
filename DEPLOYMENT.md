# Deployment Guide

## Local development

See the commands in `README.md`. Backend binds to loopback by default; Vite also binds to `127.0.0.1` and proxies API calls. Keep `AI_MODE=mock` until a local model is configured.

## Docker Compose

```bash
docker compose up --build
```

Visit `http://127.0.0.1:8080`. The UI is published on loopback; the API is internal to the Compose network. `agent-data` stores dataset SQLite files and catalog metadata across container restarts. To remove data deliberately, run `docker compose down -v`.

Compose health checks wait for API readiness before starting the UI. Backend and web containers use non-root users. The default backend image has no llama.cpp dependency or model weights.

### Optional GGUF model mount

Install the optional Python package/build image and mount a host model read-only using the overlay:

```bash
export MODEL_HOST_PATH=/absolute/path/to/model.gguf
docker compose -f compose.yaml -f compose.model.yaml up --build
```

On PowerShell, set `$env:MODEL_HOST_PATH = 'C:\path\to\model.gguf'` before running Compose. Model package compilation, memory use and inference speed vary by platform; this path is not currently build-tested.

## CI

`.github/workflows/ci.yml` runs on push and pull request. It uses synthetic data and mock mode; no API keys or weights are needed. Jobs check Python lint/tests/coverage/dependencies, frontend unit tests/lint/build, and Docker images. The workflow has not yet run remotely.

## Operations

- Bind published ports to loopback unless authentication and authorization have been implemented.
- Use a local volume with adequate disk space. Uploads are not retained after ingestion; databases and catalog remain until dataset deletion or volume removal.
- Back up the Compose data volume before upgrades. The app has no automated backup or migration system yet.
- Optional GGUF weights must be licensed for your usage and mounted read-only. Never place them in Git or an image.
- Check `GET /health/live` and `GET /health/ready`; readiness does not validate a local GGUF file until a query uses it.
