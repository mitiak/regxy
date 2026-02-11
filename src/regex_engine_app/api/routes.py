from fastapi import APIRouter, Depends, HTTPException

from regex_engine_app.api.auth import TenantContext, get_tenant_context
from regex_engine_app.api.schemas import ScanDetailResponse, ScanRequest, ScanResponse
from regex_engine_app.services.scanner import (
    ScanValidationError,
    get_scan_details,
    list_scans_details,
    run_scan,
)

router = APIRouter(prefix="/api/v1", tags=["scans"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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

    return ScanResponse(
        scan_id=scan_id,
        source_type=request.source_type,
        locator_type=request.locator_type,
        location=request.location,
        matches=matches,
        status=status,
        created_at=created_at,
    )


@router.get("/scans", response_model=list[ScanDetailResponse])
def list_scans(tenant: TenantContext = Depends(get_tenant_context)) -> list[ScanDetailResponse]:
    return [
        ScanDetailResponse.model_validate(item)
        for item in list_scans_details(tenant_id=tenant.tenant_id)
    ]


@router.get("/scans/{scan_id}", response_model=ScanDetailResponse)
def get_scan(scan_id: int, tenant: TenantContext = Depends(get_tenant_context)) -> ScanDetailResponse:
    scan = get_scan_details(tenant_id=tenant.tenant_id, scan_id=scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="scan not found")
    return ScanDetailResponse.model_validate(scan)
