from regex_engine_app.core.settings import clear_settings_cache, get_settings


def test_settings_defaults() -> None:
    clear_settings_cache()
    settings = get_settings()

    assert settings.app_title == "Regex Engine API"
    assert settings.app_version == "0.1.0"
    assert str(settings.db_path).endswith("regex_engine.db")
    assert settings.http_timeout_seconds == 15.0
    assert settings.log_level == "INFO"
    assert settings.seed_demo_tenants is True
    assert settings.tenant_a.api_key == "demo-key-tenant-a"
    assert settings.tenant_b.api_key == "demo-key-tenant-b"


def test_settings_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("REGEX_ENGINE_APP_TITLE", "Custom Regex App")
    monkeypatch.setenv("REGEX_ENGINE_APP_VERSION", "2.3.4")
    monkeypatch.setenv("REGEX_ENGINE_DB_PATH", "./tmp/custom.db")
    monkeypatch.setenv("REGEX_ENGINE_LOG_LEVEL", "debug")
    monkeypatch.setenv("REGEX_ENGINE_HTTP_TIMEOUT_SECONDS", "3.5")
    monkeypatch.setenv("REGEX_ENGINE_SEED_DEMO_TENANTS", "false")
    monkeypatch.setenv("REGEX_ENGINE_TENANT_A_NAME", "alpha")
    monkeypatch.setenv("REGEX_ENGINE_TENANT_A_API_KEY", "alpha-key")
    monkeypatch.setenv("REGEX_ENGINE_TENANT_B_NAME", "beta")
    monkeypatch.setenv("REGEX_ENGINE_TENANT_B_API_KEY", "beta-key")

    clear_settings_cache()
    settings = get_settings()

    assert settings.app_title == "Custom Regex App"
    assert settings.app_version == "2.3.4"
    assert str(settings.db_path) == "tmp/custom.db"
    assert settings.log_level == "DEBUG"
    assert settings.http_timeout_seconds == 3.5
    assert settings.seed_demo_tenants is False
    assert settings.tenant_a.name == "alpha"
    assert settings.tenant_a.api_key == "alpha-key"
    assert settings.tenant_b.name == "beta"
    assert settings.tenant_b.api_key == "beta-key"

    clear_settings_cache()
