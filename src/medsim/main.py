"""Minimal service health endpoints; no medical advice endpoint."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from medsim.config import Settings
from medsim.providers import HTTPModelProvider


def database_ready(engine) -> bool:
    """Check connectivity and presence of the expected migration."""
    try:
        with engine.connect() as connection:
            return connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar() == "0003"
    except SQLAlchemyError:
        return False


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct an app without contacting external dependencies at import."""
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = create_engine(config.database_url, connect_args={"connect_timeout": 3})
        async with httpx.AsyncClient() as client:
            app.state.engine = engine
            app.state.provider = HTTPModelProvider(config, client)
            logger.info("MedSim service started")
            try:
                yield
            finally:
                await run_in_threadpool(engine.dispose)

    app = FastAPI(title="MedSim-Tutor", version="0.1.0", lifespan=lifespan)

    if config.explorer_enabled and config.app_env != "production":
        from medsim.explorer.routes import router

        app.include_router(router)

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    async def ready(request: Request) -> JSONResponse:
        database = await run_in_threadpool(database_ready, request.app.state.engine)
        model = await request.app.state.provider.ready()
        ok = database and model
        return JSONResponse(
            {"status": "ready" if ok else "not_ready", "database": database, "model": model},
            status_code=200 if ok else 503,
        )

    return app


app = create_app()
