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
