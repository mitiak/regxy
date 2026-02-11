import time
from pathlib import Path

from fastapi.testclient import TestClient

from regex_engine_app.main import create_app

TENANT_A_HEADERS = {"X-API-Key": "demo-key-tenant-a"}
TENANT_B_HEADERS = {"X-API-Key": "demo-key-tenant-b"}


def test_health_endpoint() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Request-ID" in response.headers


def test_request_id_passthrough() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/health", headers={"X-Request-ID": "req-test-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-test-123"


def test_scan_source_code_from_filesystem(tmp_path: Path) -> None:
    source_file = tmp_path / "sample.py"
    source_file.write_text("import os\nimport re\n", encoding="utf-8")

    client = TestClient(create_app())
    response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
            "encoding": "utf-8",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["matches"] == ["import os", "import re"]
    assert body["queued_at"] is not None
    assert body["started_at"] is not None
    assert body["completed_at"] is not None
    assert body["failed_at"] is None
    assert body["canceled_at"] is None


def test_async_scan_source_code_from_filesystem(tmp_path: Path) -> None:
    source_file = tmp_path / "sample_async.py"
    source_file.write_text("import os\nimport re\n", encoding="utf-8")

    client = TestClient(create_app())
    response = client.post(
        "/api/v1/scans/async",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
            "encoding": "utf-8",
        },
    )

    assert response.status_code == 202
    queued = response.json()
    assert queued["status"] == "queued"
    assert queued["queued_at"] is not None

    details_response = client.get(
        f"/api/v1/scans/{queued['scan_id']}",
        headers=TENANT_A_HEADERS,
    )
    assert details_response.status_code == 200
    details = details_response.json()
    assert details["scan_id"] == queued["scan_id"]
    assert details["status"] == "completed"
    assert details["matches"] == [
        {"pattern": r"import\s+\w+", "matched_text": "import os"},
        {"pattern": r"import\s+\w+", "matched_text": "import re"},
    ]


def test_cancel_scan(tmp_path: Path, monkeypatch) -> None:
    from regex_engine_app.api import routes

    monkeypatch.setattr(routes, "execute_async_scan_job", lambda scan_id, request: None)
    source_file = tmp_path / "cancel.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans/async",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert create_response.status_code == 202
    scan_id = create_response.json()["scan_id"]

    cancel_response = client.post(f"/api/v1/scans/{scan_id}/cancel", headers=TENANT_A_HEADERS)
    assert cancel_response.status_code == 200
    canceled = cancel_response.json()
    assert canceled["status"] == "canceled"
    assert canceled["canceled_at"] is not None


def test_retry_failed_scan(tmp_path: Path) -> None:
    source_file = tmp_path / "retry_failed.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans/async",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": ["("],
        },
    )
    assert create_response.status_code == 202
    original_id = create_response.json()["scan_id"]

    failed = False
    for _ in range(30):
        details = client.get(f"/api/v1/scans/{original_id}", headers=TENANT_A_HEADERS)
        assert details.status_code == 200
        body = details.json()
        if body["status"] == "failed":
            failed = True
            assert body["failed_at"] is not None
            assert body["error_message"] is not None
            break
        time.sleep(0.01)
    assert failed is True

    retry_response = client.post(f"/api/v1/scans/{original_id}/retry", headers=TENANT_A_HEADERS)
    assert retry_response.status_code == 202
    retried = retry_response.json()
    assert retried["status"] == "queued"
    assert retried["scan_id"] != original_id


def test_retry_rejects_non_terminal_scan(tmp_path: Path, monkeypatch) -> None:
    from regex_engine_app.api import routes

    monkeypatch.setattr(routes, "execute_async_scan_job", lambda scan_id, request: None)
    source_file = tmp_path / "retry_queued.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans/async",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert create_response.status_code == 202
    scan_id = create_response.json()["scan_id"]

    retry_response = client.post(f"/api/v1/scans/{scan_id}/retry", headers=TENANT_A_HEADERS)
    assert retry_response.status_code == 409


def test_retry_completed_scan_returns_terminal_state_message(tmp_path: Path) -> None:
    source_file = tmp_path / "completed.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert create_response.status_code == 200
    scan_id = create_response.json()["scan_id"]

    retry_response = client.post(f"/api/v1/scans/{scan_id}/retry", headers=TENANT_A_HEADERS)
    assert retry_response.status_code == 409
    assert retry_response.json()["detail"] == "scan in terminal state: completed"


def test_list_scans_returns_scan_details(tmp_path: Path) -> None:
    source_file = tmp_path / "sample.py"
    source_file.write_text("import os\nimport re\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
            "encoding": "utf-8",
        },
    )
    assert create_response.status_code == 200
    created_scan = create_response.json()

    list_response = client.get("/api/v1/scans", headers=TENANT_A_HEADERS)
    assert list_response.status_code == 200

    scans = list_response.json()["items"]
    matched_scan = next(scan for scan in scans if scan["scan_id"] == created_scan["scan_id"])

    assert matched_scan["source_type"] == "source_code"
    assert matched_scan["locator_type"] == "filesystem"
    assert matched_scan["location"] == str(source_file)
    assert matched_scan["status"] == "completed"
    assert matched_scan["matches"] == [
        {"pattern": r"import\s+\w+", "matched_text": "import os"},
        {"pattern": r"import\s+\w+", "matched_text": "import re"},
    ]


def test_missing_api_key_rejected(tmp_path: Path) -> None:
    source_file = tmp_path / "sample.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    response = client.post(
        "/api/v1/scans",
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing X-API-Key header"


def test_scan_list_is_tenant_isolated(tmp_path: Path) -> None:
    tenant_a_file = tmp_path / "tenant_a.py"
    tenant_a_file.write_text("import os\n", encoding="utf-8")
    tenant_b_file = tmp_path / "tenant_b.py"
    tenant_b_file.write_text("import re\n", encoding="utf-8")

    client = TestClient(create_app())
    response_a = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(tenant_a_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    response_b = client.post(
        "/api/v1/scans",
        headers=TENANT_B_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(tenant_b_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert response_a.status_code == 200
    assert response_b.status_code == 200
    scan_a = response_a.json()["scan_id"]
    scan_b = response_b.json()["scan_id"]

    list_a = client.get("/api/v1/scans", headers=TENANT_A_HEADERS)
    list_b = client.get("/api/v1/scans", headers=TENANT_B_HEADERS)
    assert list_a.status_code == 200
    assert list_b.status_code == 200

    ids_a = {item["scan_id"] for item in list_a.json()["items"]}
    ids_b = {item["scan_id"] for item in list_b.json()["items"]}
    assert scan_a in ids_a
    assert scan_a not in ids_b
    assert scan_b in ids_b
    assert scan_b not in ids_a


def test_get_scan_by_id_returns_details_for_tenant(tmp_path: Path) -> None:
    source_file = tmp_path / "single.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert create_response.status_code == 200
    scan_id = create_response.json()["scan_id"]

    get_response = client.get(f"/api/v1/scans/{scan_id}", headers=TENANT_A_HEADERS)
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["scan_id"] == scan_id
    assert body["location"] == str(source_file)
    assert body["matches"] == [{"pattern": r"import\s+\w+", "matched_text": "import os"}]


def test_get_scan_by_id_is_tenant_isolated(tmp_path: Path) -> None:
    source_file = tmp_path / "tenant_scan.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    create_response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert create_response.status_code == 200
    scan_id = create_response.json()["scan_id"]

    get_response = client.get(f"/api/v1/scans/{scan_id}", headers=TENANT_B_HEADERS)
    assert get_response.status_code == 404
    assert get_response.json()["detail"] == "scan not found"


def test_list_scans_supports_pagination_and_filters(tmp_path: Path) -> None:
    file1 = tmp_path / "ok_1.py"
    file1.write_text("import os\n", encoding="utf-8")
    file2 = tmp_path / "ok_2.py"
    file2.write_text("import re\n", encoding="utf-8")
    file3 = tmp_path / "bad.py"
    file3.write_text("import json\n", encoding="utf-8")

    client = TestClient(create_app())
    r1 = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(file1),
            "patterns": [r"import\s+\w+"],
        },
    )
    r2 = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(file2),
            "patterns": [r"import\s+\w+"],
        },
    )
    r3 = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(file3),
            "patterns": ["("],
        },
    )
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 400

    page_1 = client.get("/api/v1/scans?limit=1&offset=0", headers=TENANT_A_HEADERS)
    page_2 = client.get("/api/v1/scans?limit=1&offset=1", headers=TENANT_A_HEADERS)
    assert page_1.status_code == 200
    assert page_2.status_code == 200
    assert page_1.json()["limit"] == 1
    assert page_1.json()["offset"] == 0
    assert page_1.json()["total"] >= 3
    assert len(page_1.json()["items"]) == 1
    assert len(page_2.json()["items"]) == 1
    assert page_1.json()["items"][0]["scan_id"] != page_2.json()["items"][0]["scan_id"]

    failed_only = client.get("/api/v1/scans?status=failed", headers=TENANT_A_HEADERS)
    assert failed_only.status_code == 200
    assert len(failed_only.json()["items"]) >= 1
    assert all(item["status"] == "failed" for item in failed_only.json()["items"])


def test_metrics_endpoint_exposes_prometheus_format(tmp_path: Path) -> None:
    source_file = tmp_path / "metric_sample.py"
    source_file.write_text("import os\n", encoding="utf-8")

    client = TestClient(create_app())
    health_response = client.get("/api/v1/health")
    assert health_response.status_code == 200

    scan_response = client.post(
        "/api/v1/scans",
        headers=TENANT_A_HEADERS,
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": str(source_file),
            "patterns": [r"import\s+\w+"],
        },
    )
    assert scan_response.status_code == 200

    metrics_response = client.get("/api/v1/metrics")
    assert metrics_response.status_code == 200
    body = metrics_response.text
    assert "# HELP http_requests_total" in body
    assert "http_requests_total{" in body
    assert "http_request_duration_seconds_bucket{" in body
    assert "regex_engine_scans_total{status=\"completed\"}" in body
