# Framework Overview, Implemented Features, and Roadmap

## 1) Framework overview

This project is a Python service built with FastAPI to scan different sources using regex rules.

Core framework choices:

- **Web framework**: FastAPI (sync + async-friendly API layer, OpenAPI/Swagger built in)
- **Runtime**: Uvicorn (ASGI server)
- **Dependency/env management**: `uv`
- **Database**: SQLite (lightweight persistence for scans and matches)
- **Testing**: pytest (unit/API + full E2E flows)
- **Observability**: structured JSON logging, request IDs, Prometheus-style metrics endpoint

Design principles used:

- Layered architecture (API -> Service -> Adapters/DB)
- Tenant isolation via API key-based auth
- Clear scan lifecycle model (`queued`, `started`, `completed`, `failed`, `canceled`)
- Extensibility for new source types and scan use cases

## 2) Architecture summary

### API layer

Located under `src/regex_engine_app/api`.

Responsibilities:

- Request/response validation (Pydantic models)
- Route handlers
- Auth enforcement (`X-API-Key`)
- HTTP error mapping and status codes

### Service layer

Located under `src/regex_engine_app/services`.

Responsibilities:

- Scan orchestration
- Sync scan execution
- Async/background scan scheduling and execution
- Cancel/retry logic
- Lifecycle transitions and metrics updates

### Adapter layer

Located under `src/regex_engine_app/adapters`.

Responsibilities:

- HTTP fetch adapter (custom headers + configurable timeout)
- Filesystem reader (encoding support)
- Notebook parser (scan only code-cell `source` fields)

### Data layer

Located under `src/regex_engine_app/db`.

Responsibilities:

- Schema initialization/migration-safe column setup
- Tenant and API key persistence
- Scan and match persistence
- Lifecycle timestamps and error messages
- Filtered/paginated scan querying

### Core platform

Located under `src/regex_engine_app/core`.

Responsibilities:

- Typed environment settings
- Structured logging configuration
- Request context (`X-Request-ID`)
- Metrics registry and Prometheus export

## 3) Implemented features (list)

### Functional scanning

- Website scan (HTTP source)
- Source code scan (filesystem and HTTP)
- Notebook scan (filesystem and HTTP; scans only code-cell `source`)
- Regex matching across provided pattern list

### API capabilities

- `POST /api/v1/scans` (sync execution)
- `POST /api/v1/scans/async` (background execution)
- `GET /api/v1/scans` (tenant-scoped list with pagination/filter/sort)
- `GET /api/v1/scans/{scan_id}` (tenant-scoped details)
- `POST /api/v1/scans/{scan_id}/cancel` (cancel queued/started scans)
- `POST /api/v1/scans/{scan_id}/retry` (retry failed/canceled scans)
- `GET /api/v1/health`
- `GET /api/v1/metrics`

### Multi-tenant auth/isolation

- API key auth (`X-API-Key`)
- Tenant isolation across list/get/cancel/retry operations
- Seeded demo tenants/keys for local testing

### Lifecycle tracking

- Explicit lifecycle timestamps per scan:
  - `queued_at`, `started_at`, `completed_at`, `failed_at`, `canceled_at`
- Error capture for failed scans (`error_message`)

### Observability/operations

- Structured JSON logs
- Request ID propagation (`X-Request-ID`)
- Prometheus-style metrics:
  - `http_requests_total`
  - `http_request_duration_seconds` histogram
  - `regex_engine_scans_total{status=...}`

### Configuration

- Typed settings with env overrides:
  - app metadata, DB path, logging level, HTTP timeout, tenant seeding and demo key config

### Test coverage

- Unit/API tests for core behavior, auth, tenant isolation, lifecycle, async flows
- Full E2E tests against live server process for critical end-to-end scenarios

## 4) Implemented features (short summary)

The framework supports both synchronous and asynchronous scan execution, tenant-safe data isolation, complete lifecycle visibility (including timestamps and error state), and operational observability. It is production-oriented in structure, test coverage, and API design, while still lightweight (FastAPI + SQLite) for local development and assignment delivery.

## 5) Roadmap (future features)

### Priority 1

- Durable async job backend (Redis/Celery/RQ) instead of in-process background tasks
- Retry policy with backoff and max-attempt strategy
- Scan timeout controls and regex catastrophic-backtracking safeguards
- Filesystem allowlist/sandbox boundaries per tenant

### Priority 2

- API key lifecycle hardening (hashing, expiry, rotation, revoke, last-used audit)
- Per-key scopes/roles (read-only, scan-create, admin)
- Rate limits and per-tenant quotas (requests/day, bytes scanned, concurrent scans)
- Retention policies and cleanup jobs for old scan data

### Priority 3

- DB migration framework (Alembic) for controlled schema evolution
- CI quality gates (ruff, mypy, coverage threshold, Docker build verification)
- Export/report endpoints (CSV/JSON summaries)
- Optional web UI for scan submission/monitoring

### Priority 4

- Additional source adapters (Git repos, object storage, archives)
- Rule set management and versioning
- OpenTelemetry tracing and richer dashboards/alerts

## 6) Suggested next implementation order

1. Durable async queue + worker
2. Regex timeout/safety guardrails
3. Filesystem path policy + tenant quotas
4. API key hardening and scoped authorization
5. Alembic migrations + CI gates
