import os
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TERMINAL_STATUSES = {"completed", "failed", "canceled"}


@dataclass(frozen=True)
class E2EServer:
    base_url: str


@dataclass(frozen=True)
class DelaySourceServer:
    url: str


class _DelayedSourceHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/code.py":
            self.send_response(404)
            self.end_headers()
            return

        time.sleep(1.25)
        body = b"import os\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return



def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def e2e_server(tmp_path_factory: pytest.TempPathFactory) -> E2EServer:
    db_dir = tmp_path_factory.mktemp("e2e-db")
    db_path = db_dir / "regex_engine_e2e.db"
    port = _free_port()

    env = os.environ.copy()
    env["REGEX_ENGINE_DB_PATH"] = str(db_path)
    env["REGEX_ENGINE_LOG_LEVEL"] = "INFO"

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "regex_engine_app.main:app",
            "--app-dir",
            "src",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15
    last_error = None
    while time.time() < deadline:
        try:
            response = httpx.get(f"{base_url}/api/v1/health", timeout=1.0)
            if response.status_code == 200:
                yield E2EServer(base_url=base_url)
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                return
        except Exception as exc:  # pragma: no cover - startup polling
            last_error = exc
        time.sleep(0.15)

    proc.terminate()
    raise RuntimeError(f"Failed to start e2e server. Last error: {last_error}")


@pytest.fixture(scope="module")
def delayed_source_server() -> DelaySourceServer:
    port = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), _DelayedSourceHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield DelaySourceServer(url=f"http://127.0.0.1:{port}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)



def _headers(api_key: str) -> dict[str, str]:
    return {"X-API-Key": api_key}



def _poll_scan(base_url: str, api_key: str, scan_id: int, timeout_seconds: float = 10.0) -> dict:
    deadline = time.time() + timeout_seconds
    last_payload: dict | None = None

    while time.time() < deadline:
        response = httpx.get(
            f"{base_url}/api/v1/scans/{scan_id}",
            headers=_headers(api_key),
            timeout=2.0,
        )
        assert response.status_code == 200
        payload = response.json()
        last_payload = payload
        if payload["status"] in TERMINAL_STATUSES:
            return payload
        time.sleep(0.1)

    raise AssertionError(f"Scan {scan_id} did not reach terminal state. Last payload: {last_payload}")



def test_e2e_full_sync_scan_happy_path(e2e_server: E2EServer) -> None:
    response = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": [r"import\s+\w+"],
            "encoding": "utf-8",
        },
        timeout=10.0,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["queued_at"] is not None
    assert body["started_at"] is not None
    assert body["completed_at"] is not None
    assert body["failed_at"] is None
    assert "import os" in body["matches"]



def test_e2e_full_async_scan_happy_path(e2e_server: E2EServer) -> None:
    queued = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/async",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": [r"import\s+\w+"],
            "encoding": "utf-8",
        },
        timeout=10.0,
    )
    assert queued.status_code == 202
    queued_body = queued.json()
    assert queued_body["status"] == "queued"

    final = _poll_scan(e2e_server.base_url, "demo-key-tenant-a", queued_body["scan_id"])
    assert final["status"] == "completed"
    assert final["queued_at"] is not None
    assert final["started_at"] is not None
    assert final["completed_at"] is not None



def test_e2e_async_failure(e2e_server: E2EServer) -> None:
    queued = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/async",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": ["("],
            "encoding": "utf-8",
        },
        timeout=10.0,
    )
    assert queued.status_code == 202

    final = _poll_scan(e2e_server.base_url, "demo-key-tenant-a", queued.json()["scan_id"])
    assert final["status"] == "failed"
    assert final["failed_at"] is not None
    assert final["error_message"] is not None



def test_e2e_cancel_flow(e2e_server: E2EServer, delayed_source_server: DelaySourceServer) -> None:
    queued = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/async",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "http",
            "location": f"{delayed_source_server.url}/code.py",
            "patterns": [r"import\s+\w+"],
        },
        timeout=10.0,
    )
    assert queued.status_code == 202
    scan_id = queued.json()["scan_id"]

    cancel = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/{scan_id}/cancel",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    assert cancel.status_code == 200
    cancel_body = cancel.json()
    assert cancel_body["status"] == "canceled"
    assert cancel_body["canceled_at"] is not None

    details = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans/{scan_id}",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    assert details.status_code == 200
    assert details.json()["status"] == "canceled"



def test_e2e_retry_flow(e2e_server: E2EServer) -> None:
    failed = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/async",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": ["("],
        },
        timeout=10.0,
    )
    assert failed.status_code == 202
    failed_scan_id = failed.json()["scan_id"]

    failed_final = _poll_scan(e2e_server.base_url, "demo-key-tenant-a", failed_scan_id)
    assert failed_final["status"] == "failed"

    retried = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/{failed_scan_id}/retry",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    assert retried.status_code == 202
    retried_id = retried.json()["scan_id"]
    assert retried_id != failed_scan_id

    retried_final = _poll_scan(e2e_server.base_url, "demo-key-tenant-a", retried_id)
    assert retried_final["status"] == "failed"



def test_e2e_tenant_isolation(e2e_server: E2EServer) -> None:
    created = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": [r"import\s+\w+"],
        },
        timeout=10.0,
    )
    assert created.status_code == 200
    scan_id = created.json()["scan_id"]

    other_get = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans/{scan_id}",
        headers=_headers("demo-key-tenant-b"),
        timeout=10.0,
    )
    assert other_get.status_code == 404

    other_list = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans",
        headers=_headers("demo-key-tenant-b"),
        timeout=10.0,
    )
    assert other_list.status_code == 200
    ids = {item["scan_id"] for item in other_list.json()["items"]}
    assert scan_id not in ids



def test_e2e_pagination_and_filter(e2e_server: E2EServer) -> None:
    ok_1 = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": [r"import\s+\w+"],
        },
        timeout=10.0,
    )
    ok_2 = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": [r"import\s+\w+"],
        },
        timeout=10.0,
    )
    failed = httpx.post(
        f"{e2e_server.base_url}/api/v1/scans/async",
        headers={**_headers("demo-key-tenant-a"), "Content-Type": "application/json"},
        json={
            "source_type": "source_code",
            "locator_type": "filesystem",
            "location": "examples/source/sample.py",
            "patterns": ["("],
        },
        timeout=10.0,
    )
    assert ok_1.status_code == 200
    assert ok_2.status_code == 200
    assert failed.status_code == 202

    _poll_scan(e2e_server.base_url, "demo-key-tenant-a", failed.json()["scan_id"])

    page_1 = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans?limit=1&offset=0&sort_by=id&sort_order=desc",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    page_2 = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans?limit=1&offset=1&sort_by=id&sort_order=desc",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    assert page_1.status_code == 200
    assert page_2.status_code == 200
    p1 = page_1.json()
    p2 = page_2.json()
    assert p1["limit"] == 1
    assert p1["offset"] == 0
    assert p1["total"] >= 3
    assert len(p1["items"]) == 1
    assert len(p2["items"]) == 1
    assert p1["items"][0]["scan_id"] != p2["items"][0]["scan_id"]

    failed_only = httpx.get(
        f"{e2e_server.base_url}/api/v1/scans?status=failed",
        headers=_headers("demo-key-tenant-a"),
        timeout=10.0,
    )
    assert failed_only.status_code == 200
    assert all(item["status"] == "failed" for item in failed_only.json()["items"])
