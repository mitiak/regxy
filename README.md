# Regex Engine (Home Assignment)

FastAPI web service that applies regex patterns on websites, source code, and notebook files.

Detailed framework explanation, implemented feature summary, and roadmap:

- `FRAMEWORK_AND_ROADMAP.md`

## Project structure

- `src/regex_engine_app/main.py` - app bootstrap
- `src/regex_engine_app/api/` - HTTP routes and request/response schemas
- `src/regex_engine_app/services/` - scan orchestration and regex engine logic
- `src/regex_engine_app/adapters/` - source readers (HTTP/filesystem/notebook)
- `src/regex_engine_app/db/` - SQLite initialization and persistence
- `examples/` - demo inputs for all use cases
- `tests/` - unit/API tests

## Prerequisites

- Python 3.11+
- `uv` installed

## Config and environment management

Runtime config is environment-driven via typed settings (`src/regex_engine_app/core/settings.py`).

Supported variables:

- `REGEX_ENGINE_APP_TITLE` (default: `Regex Engine API`)
- `REGEX_ENGINE_APP_VERSION` (default: `0.1.0`)
- `REGEX_ENGINE_DB_PATH` (default: `./regex_engine.db`)
- `REGEX_ENGINE_LOG_LEVEL` (default: `INFO`)
- `REGEX_ENGINE_HTTP_TIMEOUT_SECONDS` (default: `15.0`)
- `REGEX_ENGINE_SEED_DEMO_TENANTS` (default: `true`)
- `REGEX_ENGINE_TENANT_A_NAME` (default: `tenant-a`)
- `REGEX_ENGINE_TENANT_A_API_KEY` (default: `demo-key-tenant-a`)
- `REGEX_ENGINE_TENANT_B_NAME` (default: `tenant-b`)
- `REGEX_ENGINE_TENANT_B_API_KEY` (default: `demo-key-tenant-b`)

Example startup with overrides:

```bash
REGEX_ENGINE_DB_PATH=./data/regex.db \
REGEX_ENGINE_LOG_LEVEL=DEBUG \
REGEX_ENGINE_HTTP_TIMEOUT_SECONDS=8 \
uv run uvicorn regex_engine_app.main:app --app-dir src --reload
```

## Setup and run (command by command)

1. Install dependencies and create virtual environment:

```bash
uv sync
```

2. Start the API:

```bash
uv run uvicorn regex_engine_app.main:app --app-dir src --reload
```

3. Verify health:

```bash
curl http://127.0.0.1:8000/api/v1/health
```

Expected response:

```json
{"status":"ok"}
```

## Auth and tenant isolation

All `/api/v1/scans` endpoints require `X-API-Key`.

Demo keys seeded by default:

- `demo-key-tenant-a`
- `demo-key-tenant-b`

Scans are isolated per tenant key. A tenant can only list its own scans.

## Observability and operations

Implemented:

- Structured JSON logs for all application logs
- Request correlation with `X-Request-ID` (generated if missing, echoed in response)
- Prometheus-style metrics endpoint: `GET /api/v1/metrics`
- HTTP request metrics:
  - `http_requests_total`
  - `http_request_duration_seconds` histogram
- Scan outcome counter:
  - `regex_engine_scans_total{status="completed|failed"}`

Get metrics:

```bash
curl http://127.0.0.1:8000/api/v1/metrics
```

## Demo data included

- Website: `examples/website/index.html`
- Source code: `examples/source/sample.py`
- Notebook: `examples/notebooks/sample.ipynb`
- Swagger JSON payloads: `examples/swagger-inputs/*.json`

## Swagger request JSONs (ready to paste)

Open Swagger UI at `http://127.0.0.1:8000/docs`, expand `POST /api/v1/scans`, click **Try it out**, then paste one of these files into the request body:

- `examples/swagger-inputs/website_http.json`
- `examples/swagger-inputs/source_filesystem.json`
- `examples/swagger-inputs/source_http.json`
- `examples/swagger-inputs/notebook_filesystem.json`
- `examples/swagger-inputs/notebook_http.json`

Quick copy examples:

```bash
cat examples/swagger-inputs/website_http.json
cat examples/swagger-inputs/source_filesystem.json
```

In Swagger, also set header parameter `x-api-key` to one of the demo keys (for example `demo-key-tenant-a`) before executing.

## Start local static server for HTTP demos

Run this in a second terminal (keep it running):

```bash
cd examples
python3 -m http.server 9000
```

This exposes files under `http://127.0.0.1:9000/`.

## Use case demos

### 1) Website scan (HTTP)

Detect all hyperlinks from HTML:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "website",
    "locator_type": "http",
    "location": "http://127.0.0.1:9000/website/index.html",
    "patterns": ["href=\"[^\"]+\""],
    "headers": {"X-Demo-Request": "website-scan"}
  }'
```

### 2) Source code scan (filesystem)

Detect `import` statements in local source code:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "source_code",
    "locator_type": "filesystem",
    "location": "examples/source/sample.py",
    "patterns": ["import\\s+\\w+"],
    "encoding": "utf-8"
  }'
```

### 2c) Source code scan (async/background)

Queue scan work and get `scan_id` immediately:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans/async \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "source_code",
    "locator_type": "filesystem",
    "location": "examples/source/sample.py",
    "patterns": ["import\\s+\\w+"],
    "encoding": "utf-8"
  }'
```

Then poll status/details by ID:

```bash
curl http://127.0.0.1:8000/api/v1/scans/<scan_id> \
  -H "X-API-Key: demo-key-tenant-a"
```

### 2b) Source code scan (HTTP)

Same source, fetched via HTTP with custom headers:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "source_code",
    "locator_type": "http",
    "location": "http://127.0.0.1:9000/source/sample.py",
    "patterns": ["import\\s+\\w+"],
    "headers": {
      "Authorization": "Bearer demo-token",
      "X-Forwarded-For": "455.455.455.455"
    }
  }'
```

### 3) Notebook scan (filesystem)

Scan only notebook code-cell `source` fields:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "notebook",
    "locator_type": "filesystem",
    "location": "examples/notebooks/sample.ipynb",
    "patterns": ["import\\s+\\w+", "secret_key\\s*=\\s*\"[^\"]+\""],
    "encoding": "utf-8"
  }'
```

### 3b) Notebook scan (HTTP)

Notebook fetched from HTTP:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  -d '{
    "source_type": "notebook",
    "locator_type": "http",
    "location": "http://127.0.0.1:9000/notebooks/sample.ipynb",
    "patterns": ["import\\s+\\w+", "KEY-[0-9]+"],
    "headers": {"X-Demo-Request": "notebook-http"}
  }'
```

## Troubleshooting JSON payload escaping

If your shell command gets broken by escaping, send the JSON via heredoc:

```bash
cat <<'JSON' | curl -X POST "http://127.0.0.1:8000/api/v1/scans" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: demo-key-tenant-a" \
  --data-binary @-
{
  "source_type": "website",
  "locator_type": "http",
  "location": "http://127.0.0.1:9000/website/index.html",
  "patterns": ["href=\"[^\"]+\""],
  "headers": {"X-Demo-Request": "website-scan"}
}
JSON
```

## Notes on response

Each scan returns:

- `scan_id` (persisted in SQLite)
- `status` (`queued`, `started`, `completed`, `failed`, `canceled`)
- `matches` (all matched text)
- source metadata (`source_type`, `locator_type`, `location`)
- lifecycle fields:
  - `queued_at`
  - `started_at`
  - `completed_at`
  - `failed_at`
  - `canceled_at`
  - `error_message` (for failed scans)

`GET /api/v1/scans` returns:

- `items` (array of scan details)
- `total` (total count before pagination)
- `limit`
- `offset`

Fetch all scans for the authenticated tenant:

```bash
curl http://127.0.0.1:8000/api/v1/scans \
  -H "X-API-Key: demo-key-tenant-a"
```

Pagination and filtering are supported on `GET /api/v1/scans`:

- `limit` (1-100, default `20`)
- `offset` (default `0`)
- `status` (`queued`, `started`, `completed`, `failed`, `canceled`)
- `source_type` (`website`, `source_code`, `notebook`)
- `locator_type` (`http`, `filesystem`)
- `created_from` / `created_to` (ISO datetime)
- `sort_by` (`created_at`, `id`)
- `sort_order` (`asc`, `desc`)

Example with filters:

```bash
curl "http://127.0.0.1:8000/api/v1/scans?status=completed&source_type=source_code&limit=10&offset=0&sort_by=created_at&sort_order=desc" \
  -H "X-API-Key: demo-key-tenant-a"
```

Fetch one scan by ID for the authenticated tenant:

```bash
curl http://127.0.0.1:8000/api/v1/scans/1 \
  -H "X-API-Key: demo-key-tenant-a"
```

Cancel a queued/started async scan:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans/1/cancel \
  -H "X-API-Key: demo-key-tenant-a"
```

Retry a failed/canceled scan (creates a new queued scan):

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scans/1/retry \
  -H "X-API-Key: demo-key-tenant-a"
```

## Run tests

```bash
uv run pytest
```

Run only end-to-end flow tests:

```bash
uv run pytest tests/test_e2e_flows.py
```

## Docker

1. Build image:

```bash
docker build -t regex-engine:latest .
```

2. Run container:

```bash
docker run --rm -p 8000:8000 regex-engine:latest
```
