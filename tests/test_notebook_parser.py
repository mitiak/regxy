from regex_engine_app.adapters.notebook_parser import extract_notebook_sources


def test_extract_notebook_sources_only_source_cells() -> None:
    raw = """
    {
      "cells": [
        {"cell_type": "code", "source": ["import os\\n", "print(1)"], "outputs": [{"text": "ignored"}]},
        {"cell_type": "markdown", "source": "# Title"},
        {"cell_type": "code", "source": "import re"}
      ]
    }
    """

    result = extract_notebook_sources(raw)

    assert "import os" in result
    assert "print(1)" in result
    assert "# Title" not in result
    assert "ignored" not in result
