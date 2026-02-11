from fastapi import FastAPI

from regex_engine_app.api.routes import router
from regex_engine_app.core.logging_config import configure_logging
from regex_engine_app.db.database import init_db


def create_app() -> FastAPI:
    configure_logging()
    init_db()

    app = FastAPI(title="Regex Engine API", version="0.1.0")
    app.include_router(router)
    return app


app = create_app()
