# Deployment Guide

## Local development

See the commands in `README.md`. Backend binds to loopback by default; Vite also binds to `127.0.0.1` and proxies API calls. Keep `AI_MODE=mock` until a local model is configured.

## Docker Compose

```bash
docker compose up --build
```

Visit `http://127.0.0.1:8080`. The UI is published on loopback; the API is internal to the Compose network. `agent-data` stores dataset SQLite files and catalog metadata across container restarts. To remove data deliberately, run `docker compose down -v`.

Compose health checks wait for API readiness before starting the UI. Backend and web containers use non-root users. The default backend image has no llama.cpp dependency or model weights.

### Docker upload limits

- **FastAPI:** `MAX_UPLOAD_BYTES` defaults to 25 MiB (26,214,400 bytes) per file. Upload middleware caps the full multipart request body at that limit plus 64 KiB for multipart framing.
- **Nginx:** `client_max_body_size 26m` in `frontend/nginx.conf` caps the entire HTTP request body at 26 MiB. The defaults fit together.

When raising `MAX_UPLOAD_BYTES`, set the Nginx cap to at least the new file limit plus 64 KiB, rounding up if using MiB. Rebuild the web image and recreate the affected containers with `docker compose up --build --wait`, then check an upload near the new limit. Otherwise, Nginx may return HTTP 413 before FastAPI receives the request. The Nginx `proxy_read_timeout 120s` applies between reads from FastAPI.

Changing the published UI port alone needs no CORS change. The Docker UI sends relative `/api` requests through Nginx on the same origin. Update the CORS allowlist if a frontend on another origin calls the API directly.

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
