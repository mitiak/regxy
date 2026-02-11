import logging

import httpx
from regex_engine_app.core.settings import get_settings

logger = logging.getLogger(__name__)


def fetch_http_text(
    url: str, headers: dict[str, str] | None, timeout_seconds: float | None = None
) -> str:
    configured_timeout = get_settings().http_timeout_seconds
    effective_timeout = timeout_seconds if timeout_seconds is not None else configured_timeout
    logger.info("Fetching HTTP content", extra={"url": url})
    response = httpx.get(url, headers=headers, timeout=effective_timeout)
    response.raise_for_status()
    return response.text
