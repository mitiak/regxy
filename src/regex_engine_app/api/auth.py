from dataclasses import dataclass

from fastapi import Header, HTTPException

from regex_engine_app.db.repository import resolve_tenant_by_api_key


@dataclass(frozen=True)
class TenantContext:
    tenant_id: int
    tenant_name: str


def get_tenant_context(x_api_key: str | None = Header(default=None)) -> TenantContext:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key header")

    tenant = resolve_tenant_by_api_key(x_api_key)
    if tenant is None:
        raise HTTPException(status_code=401, detail="Invalid API key")

    return TenantContext(tenant_id=int(tenant["tenant_id"]), tenant_name=str(tenant["tenant_name"]))
