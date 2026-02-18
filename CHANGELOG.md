# Changelog

This changelog reflects the actual git commit history.

## 2026-02-11

### 0c4f844
- Create implementation plan for regex
- Established the initial implementation direction from assignment requirements, defining the core architecture and delivery scope.

### ec93e65
- Explain and fix JSON POST error
- Clarified why JSON payloads were failing in curl and provided corrected request formats to remove escaping issues.

### 9105d27
- Update swagger README examples
- Added copy-paste-ready Swagger request examples so all use cases can be tested quickly through `/docs`.

### 3a20fa4
- Fix scan POST JSON
- Corrected request example payloads to ensure valid JSON and predictable API behavior.

### f13b9e1
- Document auth and tenant isolation
- Documented API key usage and tenant boundaries to make access rules explicit for users and reviewers.

### 2c01b43
- Add scans list and detail endpoints
- Introduced persistent scan history APIs, including list and per-scan detail retrieval.

### a6b1f21
- Document scans pagination API
- Added documentation for pagination/filtering to support scalable browsing of scan history.

### 7d093b5
- Add observability and operations doc
- Documented operational visibility features (logs, request IDs, metrics) and how to consume them.

### 47c4d72
- Add config and env docs
- Added environment-driven configuration documentation to simplify setup across local and container environments.

### d1e953e
- Add async scan endpoint
- Enabled background scan execution in addition to synchronous flow, improving API flexibility for longer-running scans.

### bbaa6c5
- Align retry endpoint responses
- Standardized retry error responses so terminal-state handling is clear and consistent.

### 80b33b0
- Add end-to-end scan flows
- Added full E2E coverage for core journeys (sync, async, failure, cancel, retry, tenant isolation, pagination).

### da3b9cb
- Document framework and roadmap
- Added a high-level framework overview and forward-looking roadmap for future iterations and production hardening.
