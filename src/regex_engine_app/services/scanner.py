import logging
import re

from regex_engine_app.adapters.file_reader import read_text_file
from regex_engine_app.adapters.http_client import fetch_http_text
from regex_engine_app.adapters.notebook_parser import extract_notebook_sources
from regex_engine_app.api.schemas import LocatorType, ScanRequest, SourceType
from regex_engine_app.core.metrics import metrics_registry
from regex_engine_app.db.repository import (
    cancel_scan,
    create_scan,
    get_scan_request_payload,
    get_scan_status,
    get_scan_with_matches,
    insert_matches,
    query_scans_with_matches,
    update_scan_failed,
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
        request_payload=request.model_dump_json(),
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
        request_payload=request.model_dump_json(),
    )
    return scan_id, created_at


def execute_scan_job(scan_id: int, request: ScanRequest) -> list[str]:
    current_status = get_scan_status(scan_id=scan_id)
    if current_status == "canceled":
        logger.info("Skipping canceled scan", extra={"scan_id": scan_id})
        return []

    update_scan_status(scan_id, "started")
    try:
        raw_content = _load_raw_content(request)
        current_status = get_scan_status(scan_id=scan_id)
        if current_status == "canceled":
            logger.info("Scan canceled during execution", extra={"scan_id": scan_id})
            return []
        content = _prepare_scannable_content(request, raw_content)
        pattern_to_matches = _find_matches(content, request.patterns)

        current_status = get_scan_status(scan_id=scan_id)
        if current_status == "canceled":
            logger.info("Scan canceled before match insert", extra={"scan_id": scan_id})
            return []
        insert_matches(scan_id, pattern_to_matches)
        update_scan_status(scan_id, "completed")
        metrics_registry.inc_scan("completed")

        all_matches: list[str] = []
        for matches in pattern_to_matches.values():
            all_matches.extend(matches)

        return all_matches
    except Exception as exc:
        update_scan_failed(scan_id, error_message=str(exc))
        metrics_registry.inc_scan("failed")
        raise


def execute_async_scan_job(scan_id: int, request: ScanRequest) -> None:
    try:
        execute_scan_job(scan_id=scan_id, request=request)
    except Exception:
        logger.exception("Async scan job failed", extra={"scan_id": scan_id})


def cancel_scan_job(tenant_id: int, scan_id: int) -> bool:
    status = get_scan_status(scan_id=scan_id, tenant_id=tenant_id)
    if status is None:
        raise ScanValidationError("scan not found")
    if status in {"completed", "failed", "canceled"}:
        raise ScanValidationError(f"scan in terminal state: {status}")
    return cancel_scan(tenant_id=tenant_id, scan_id=scan_id)


def create_retry_scan_job(tenant_id: int, scan_id: int) -> tuple[int, object, ScanRequest]:
    status = get_scan_status(scan_id=scan_id, tenant_id=tenant_id)
    if status is None:
        raise ScanValidationError("scan not found")
    if status == "completed":
        raise ScanValidationError(f"scan in terminal state: {status}")
    if status not in {"failed", "canceled"}:
        raise ScanValidationError(f"retry is only allowed for failed or canceled scans (current: {status})")

    payload = get_scan_request_payload(tenant_id=tenant_id, scan_id=scan_id)
    if payload is None:
        raise ScanValidationError("scan missing request payload")

    request_payload, _ = payload

    retry_request = ScanRequest.model_validate_json(request_payload)
    retry_scan_id, created_at = create_scan(
        tenant_id=tenant_id,
        source_type=retry_request.source_type,
        locator_type=retry_request.locator_type,
        location=retry_request.location,
        status="queued",
        request_payload=retry_request.model_dump_json(),
        retry_of_scan_id=scan_id,
    )
    return retry_scan_id, created_at, retry_request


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
