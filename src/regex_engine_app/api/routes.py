from datetime import datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from regex_engine_app.api.auth import TenantContext, get_tenant_context
from regex_engine_app.api.schemas import (
    LocatorType,
    AsyncScanResponse,
    ScanDetailResponse,
    ScanListResponse,
    ScanRequest,
    ScanResponse,
    SourceType,
)
from regex_engine_app.services.scanner import (
    ScanValidationError,
    cancel_scan_job,
    create_async_scan_job,
    create_retry_scan_job,
    execute_async_scan_job,
    get_scan_details,
    list_scans_details,
    run_scan,
)
from regex_engine_app.core.metrics import metrics_registry

router = APIRouter(prefix="/api/v1", tags=["scans"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/metrics", response_class=PlainTextResponse)
def metrics() -> PlainTextResponse:
    return PlainTextResponse(metrics_registry.render_prometheus())


@router.post("/scans", response_model=ScanResponse)
def scan(
    request: ScanRequest, tenant: TenantContext = Depends(get_tenant_context)
) -> ScanResponse:
    try:
        scan_id, status, matches, created_at = run_scan(request, tenant_id=tenant.tenant_id)
    except ScanValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"scan failed: {exc}") from exc

    details = get_scan_details(tenant_id=tenant.tenant_id, scan_id=scan_id)
    return ScanResponse(
        scan_id=scan_id,
        source_type=request.source_type,
        locator_type=request.locator_type,
        location=request.location,
        matches=matches,
        status=status,
        created_at=created_at,
        queued_at=details["queued_at"] if details else None,
        started_at=details["started_at"] if details else None,
        completed_at=details["completed_at"] if details else None,
        failed_at=details["failed_at"] if details else None,
        canceled_at=details["canceled_at"] if details else None,
        error_message=details["error_message"] if details else None,
    )


@router.post("/scans/async", response_model=AsyncScanResponse, status_code=202)
def scan_async(
    request: ScanRequest,
    background_tasks: BackgroundTasks,
    tenant: TenantContext = Depends(get_tenant_context),
) -> AsyncScanResponse:
    try:
        scan_id, created_at = create_async_scan_job(request=request, tenant_id=tenant.tenant_id)
    except ScanValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"scan scheduling failed: {exc}") from exc

    background_tasks.add_task(execute_async_scan_job, scan_id=scan_id, request=request)
    return AsyncScanResponse(
        scan_id=scan_id,
        source_type=request.source_type,
        locator_type=request.locator_type,
        location=request.location,
        status="queued",
        created_at=created_at,
        queued_at=created_at,
    )


@router.post("/scans/{scan_id}/cancel", response_model=ScanDetailResponse)
def cancel_scan_endpoint(
    scan_id: int, tenant: TenantContext = Depends(get_tenant_context)
) -> ScanDetailResponse:
    try:
        canceled = cancel_scan_job(tenant_id=tenant.tenant_id, scan_id=scan_id)
    except ScanValidationError as exc:
        if str(exc) == "scan not found":
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if not canceled:
        raise HTTPException(status_code=409, detail="scan could not be canceled")

    scan = get_scan_details(tenant_id=tenant.tenant_id, scan_id=scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="scan not found")
    return ScanDetailResponse.model_validate(scan)


@router.post("/scans/{scan_id}/retry", response_model=AsyncScanResponse, status_code=202)
def retry_scan_endpoint(
    scan_id: int,
    background_tasks: BackgroundTasks,
    tenant: TenantContext = Depends(get_tenant_context),
) -> AsyncScanResponse:
    try:
        retry_scan_id, created_at, retry_request = create_retry_scan_job(
            tenant_id=tenant.tenant_id, scan_id=scan_id
        )
    except ScanValidationError as exc:
        detail = str(exc)
        if "not found" in detail:
            raise HTTPException(status_code=404, detail=detail) from exc
        raise HTTPException(status_code=409, detail=detail) from exc

    background_tasks.add_task(
        execute_async_scan_job,
        scan_id=retry_scan_id,
        request=retry_request,
    )
    return AsyncScanResponse(
        scan_id=retry_scan_id,
        source_type=retry_request.source_type,
        locator_type=retry_request.locator_type,
        location=retry_request.location,
        status="queued",
        created_at=created_at,
        queued_at=created_at,
    )


@router.get("/scans", response_model=ScanListResponse)
def list_scans(
    tenant: TenantContext = Depends(get_tenant_context),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    source_type: SourceType | None = Query(default=None),
    locator_type: LocatorType | None = Query(default=None),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    sort_by: Literal["created_at", "id"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
) -> ScanListResponse:
    result = list_scans_details(
        tenant_id=tenant.tenant_id,
        limit=limit,
        offset=offset,
        status=status,
        source_type=source_type,
        locator_type=locator_type,
        created_from=created_from.strftime("%Y-%m-%d %H:%M:%S") if created_from else None,
        created_to=created_to.strftime("%Y-%m-%d %H:%M:%S") if created_to else None,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return ScanListResponse(
        items=[ScanDetailResponse.model_validate(item) for item in result["items"]],
        total=int(result["total"]),
        limit=int(result["limit"]),
        offset=int(result["offset"]),
    )


@router.get("/scans/{scan_id}", response_model=ScanDetailResponse)
def get_scan(scan_id: int, tenant: TenantContext = Depends(get_tenant_context)) -> ScanDetailResponse:
    scan = get_scan_details(tenant_id=tenant.tenant_id, scan_id=scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="scan not found")
    return ScanDetailResponse.model_validate(scan)
