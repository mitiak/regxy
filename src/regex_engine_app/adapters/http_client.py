import logging

import httpx

logger = logging.getLogger(__name__)


def fetch_http_text(url: str, headers: dict[str, str] | None, timeout_seconds: float = 15.0) -> str:
    logger.info("Fetching HTTP content", extra={"url": url})
    response = httpx.get(url, headers=headers, timeout=timeout_seconds)
    response.raise_for_status()
    return response.text
