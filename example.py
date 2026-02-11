"""
Example client script for testing the Regex Engine API.

Before running:
1. Start the FastAPI server:
   uv run uvicorn app.main:app --reload

2. Then run:
   uv run python example.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

import httpx


BASE_URL = "http://localhost:8000"


def pretty_print(title: str, data: Dict[str, Any]) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)
    print(json.dumps(data, indent=2))


def test_html_links() -> None:
    """
    Use Case #1:
    Scan a public website for <a href="..."> links.
    """

    payload = {
        "scan_type": "html_links",
        "source": {
            "type": "http",
            "url": "https://example.com",
        },
        "patterns": [
            {
                "name": "href_extractor",
                "pattern": r'<a\s+[^>]*href=["\']([^"\']+)["\']',
                "flags": ["IGNORECASE"],
            }
        ],
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(f"{BASE_URL}/v1/scans", json=payload)

    response.raise_for_status()
    pretty_print("HTML LINKS SCAN RESULT", response.json())


def test_source_code() -> None:
    """
    Use Case #2:
    Scan local Python source file for import statements.
    """

    sample_code = """
import os
import sys
from typing import List

def hello():
    print("Hello world")
"""

    sample_file = Path("sample_code.py")
    sample_file.write_text(sample_code, encoding="utf-8")

    payload = {
        "scan_type": "source_code",
        "source": {
            "type": "file",
            "path": str(sample_file),
            "encoding": "utf-8",
        },
        "patterns": [
            {
                "name": "import_statements",
                "pattern": r"^(import\s+\w+|from\s+\w+\s+import\s+\w+)",
                "flags": ["MULTILINE"],
            }
        ],
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(f"{BASE_URL}/v1/scans", json=payload)

    response.raise_for_status()
    pretty_print("SOURCE CODE SCAN RESULT", response.json())


def test_notebook() -> None:
    """
    Use Case #3:
    Scan a minimal .ipynb notebook file for import statements.
    Only 'source' fields should be scanned.
    """

    notebook_content = {
        "cells": [
            {
                "cell_type": "code",
                "source": [
                    "import os\n",
                    "import sys\n",
                    "print('Hello notebook')\n",
                ],
                "outputs": [
                    {"output_type": "stream", "text": "Should NOT be scanned"}
                ],
            }
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 2,
    }

    notebook_path = Path("sample_notebook.ipynb")
    notebook_path.write_text(json.dumps(notebook_content), encoding="utf-8")

    payload = {
        "scan_type": "notebook",
        "source": {
            "type": "file",
            "path": str(notebook_path),
            "encoding": "utf-8",
        },
        "patterns": [
            {
                "name": "import_statements",
                "pattern": r"^(import\s+\w+)",
                "flags": ["MULTILINE"],
            }
        ],
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(f"{BASE_URL}/v1/scans", json=payload)

    response.raise_for_status()
    pretty_print("NOTEBOOK SCAN RESULT", response.json())


def main() -> None:
    print("Testing Regex Engine API...\n")

    try:
        test_html_links()
        test_source_code()
        test_notebook()
    except httpx.HTTPError as exc:
        print("HTTP request failed:", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()

