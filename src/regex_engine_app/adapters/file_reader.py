import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def read_text_file(path_str: str, encoding: str | None = "utf-8") -> str:
    path = Path(path_str)
    logger.info("Reading file", extra={"path": str(path), "encoding": encoding})
    return path.read_text(encoding=encoding or "utf-8")
