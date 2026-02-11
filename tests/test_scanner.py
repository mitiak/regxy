from regex_engine_app.api.schemas import LocatorType, ScanRequest, SourceType
from regex_engine_app.services.scanner import _find_matches


def test_find_matches_returns_all_matches() -> None:
    content = "import os\nimport re\n"
    patterns = [r"import\s+\w+"]

    result = _find_matches(content, patterns)

    assert result[patterns[0]] == ["import os", "import re"]


def test_invalid_regex_raises() -> None:
    request = ScanRequest(
        source_type=SourceType.SOURCE_CODE,
        locator_type=LocatorType.FILESYSTEM,
        location="dummy.py",
        patterns=["("],
    )

    try:
        _find_matches("abc", request.patterns)
        raised = False
    except ValueError:
        raised = True

    assert raised is True
