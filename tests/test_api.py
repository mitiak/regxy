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

    scans = list_response.json()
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

    ids_a = {item["scan_id"] for item in list_a.json()}
    ids_b = {item["scan_id"] for item in list_b.json()}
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
