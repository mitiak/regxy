from pathlib import Path

from fastapi.testclient import TestClient

from regex_engine_app.main import create_app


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

    list_response = client.get("/api/v1/scans")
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
