import logging
import re

from regex_engine_app.adapters.file_reader import read_text_file
from regex_engine_app.adapters.http_client import fetch_http_text
from regex_engine_app.adapters.notebook_parser import extract_notebook_sources
from regex_engine_app.api.schemas import LocatorType, ScanRequest, SourceType
from regex_engine_app.core.metrics import metrics_registry
from regex_engine_app.db.repository import (
    create_scan,
    get_scan_with_matches,
    insert_matches,
    query_scans_with_matches,
    update_scan_status,
)

logger = logging.getLogger(__name__)


class ScanValidationError(ValueError):
    """Raised for invalid scan requests."""


def _load_raw_content(request: ScanRequest) -> str:
    if request.source_type == SourceType.WEBSITE and request.locator_type != LocatorType.HTTP:
        raise ScanValidationError("website source_type only supports locator_type=http")

    if request.locator_type == LocatorType.HTTP:
        return fetch_http_text(request.location, request.headers)

    return read_text_file(request.location, request.encoding)


def _prepare_scannable_content(request: ScanRequest, raw_content: str) -> str:
    if request.source_type == SourceType.NOTEBOOK:
        return extract_notebook_sources(raw_content)
    return raw_content


def _find_matches(content: str, patterns: list[str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for pattern in patterns:
        try:
            compiled = re.compile(pattern, flags=re.MULTILINE)
        except re.error as exc:
            raise ScanValidationError(f"invalid regex pattern '{pattern}': {exc}") from exc

        found = [match.group(0) for match in compiled.finditer(content)]
        result[pattern] = found
    return result


def run_scan(request: ScanRequest, tenant_id: int) -> tuple[int, str, list[str], object]:
    logger.info(
        "Running scan",
        extra={
            "source_type": request.source_type,
            "locator_type": request.locator_type,
            "location": request.location,
        },
    )

    scan_id, created_at = create_scan(
        tenant_id=tenant_id,
        source_type=request.source_type,
        locator_type=request.locator_type,
        location=request.location,
        status="started",
    )

    all_matches = execute_scan_job(scan_id=scan_id, request=request)
    return scan_id, "completed", all_matches, created_at


def create_async_scan_job(request: ScanRequest, tenant_id: int) -> tuple[int, object]:
    logger.info(
        "Creating async scan job",
        extra={
            "source_type": request.source_type,
            "locator_type": request.locator_type,
            "location": request.location,
        },
    )
    scan_id, created_at = create_scan(
        tenant_id=tenant_id,
        source_type=request.source_type,
        locator_type=request.locator_type,
        location=request.location,
        status="queued",
    )
    return scan_id, created_at


def execute_scan_job(scan_id: int, request: ScanRequest) -> list[str]:
    update_scan_status(scan_id, "started")
    try:
        raw_content = _load_raw_content(request)
        content = _prepare_scannable_content(request, raw_content)
        pattern_to_matches = _find_matches(content, request.patterns)

        insert_matches(scan_id, pattern_to_matches)
        update_scan_status(scan_id, "completed")
        metrics_registry.inc_scan("completed")

        all_matches: list[str] = []
        for matches in pattern_to_matches.values():
            all_matches.extend(matches)

        return all_matches
    except Exception:
        update_scan_status(scan_id, "failed")
        metrics_registry.inc_scan("failed")
        raise


def execute_async_scan_job(scan_id: int, request: ScanRequest) -> None:
    try:
        execute_scan_job(scan_id=scan_id, request=request)
    except Exception:
        logger.exception("Async scan job failed", extra={"scan_id": scan_id})


def list_scans_details(
    tenant_id: int,
    limit: int,
    offset: int,
    status: str | None = None,
    source_type: str | None = None,
    locator_type: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict[str, object]:
    logger.info("Listing scans details", extra={"tenant_id": tenant_id})
    return query_scans_with_matches(
        tenant_id=tenant_id,
        limit=limit,
        offset=offset,
        status=status,
        source_type=source_type,
        locator_type=locator_type,
        created_from=created_from,
        created_to=created_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )


def get_scan_details(tenant_id: int, scan_id: int) -> dict[str, object] | None:
    logger.info("Getting scan details", extra={"tenant_id": tenant_id, "scan_id": scan_id})
    return get_scan_with_matches(tenant_id=tenant_id, scan_id=scan_id)
