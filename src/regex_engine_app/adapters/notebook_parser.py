import json
from typing import Any


def extract_notebook_sources(notebook_raw: str) -> str:
    parsed: dict[str, Any] = json.loads(notebook_raw)
    cells = parsed.get("cells", [])

    sources: list[str] = []
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        if isinstance(source, list):
            sources.append("".join(source))
        elif isinstance(source, str):
            sources.append(source)

    return "\n".join(sources)
