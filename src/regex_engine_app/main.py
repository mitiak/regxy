import logging
import time
import uuid

from fastapi import FastAPI
from fastapi import Request

from regex_engine_app.api.routes import router
from regex_engine_app.core.logging_config import configure_logging
from regex_engine_app.core.metrics import metrics_registry
from regex_engine_app.core.request_context import request_id_ctx_var
from regex_engine_app.core.settings import get_settings
from regex_engine_app.db.database import init_db

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    init_db()

    app = FastAPI(title=settings.app_title, version=settings.app_version)

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration = time.perf_counter() - started
            route = request.scope.get("route")
            path = getattr(route, "path", request.url.path)
            status_code = getattr(locals().get("response"), "status_code", 500)
            metrics_registry.observe_http_request(
                method=request.method,
                path=path,
                status_code=status_code,
                duration_seconds=duration,
            )
            logger.info(
                "request_completed",
                extra={
                    "method": request.method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": round(duration * 1000, 2),
                },
            )
            request_id_ctx_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response

    app.include_router(router)
    return app


app = create_app()
