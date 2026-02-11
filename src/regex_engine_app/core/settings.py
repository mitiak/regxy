from dataclasses import dataclass
from functools import lru_cache
from os import getenv
from pathlib import Path


@dataclass(frozen=True)
class DemoTenantConfig:
    name: str
    api_key: str


@dataclass(frozen=True)
class Settings:
    app_title: str
    app_version: str
    db_path: Path
    log_level: str
    http_timeout_seconds: float
    seed_demo_tenants: bool
    tenant_a: DemoTenantConfig
    tenant_b: DemoTenantConfig


def _get_bool(name: str, default: bool) -> bool:
    raw = getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_float(name: str, default: float) -> float:
    raw = getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid float for {name}: {raw}") from exc
    if value <= 0:
        raise ValueError(f"{name} must be > 0")
    return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        app_title=getenv("REGEX_ENGINE_APP_TITLE", "Regex Engine API"),
        app_version=getenv("REGEX_ENGINE_APP_VERSION", "0.1.0"),
        db_path=Path(getenv("REGEX_ENGINE_DB_PATH", "./regex_engine.db")),
        log_level=getenv("REGEX_ENGINE_LOG_LEVEL", "INFO").upper(),
        http_timeout_seconds=_get_float("REGEX_ENGINE_HTTP_TIMEOUT_SECONDS", 15.0),
        seed_demo_tenants=_get_bool("REGEX_ENGINE_SEED_DEMO_TENANTS", True),
        tenant_a=DemoTenantConfig(
            name=getenv("REGEX_ENGINE_TENANT_A_NAME", "tenant-a"),
            api_key=getenv("REGEX_ENGINE_TENANT_A_API_KEY", "demo-key-tenant-a"),
        ),
        tenant_b=DemoTenantConfig(
            name=getenv("REGEX_ENGINE_TENANT_B_NAME", "tenant-b"),
            api_key=getenv("REGEX_ENGINE_TENANT_B_API_KEY", "demo-key-tenant-b"),
        ),
    )


def clear_settings_cache() -> None:
    get_settings.cache_clear()
