"""FastAPI application factory: middleware, error handling, startup import."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import Settings, get_settings
from app.logging_config import configure_logging

logger = logging.getLogger("app.http")


def _auto_import(settings: Settings) -> None:
    """First-run convenience: load ``AUTO_IMPORT_DIR`` if the register is empty."""
    if not settings.auto_import_dir:
        return
    from app.cli import read_data_dir
    from app.db.session import session_scope
    from app.services.import_service import import_files, latest_run

    folder = Path(settings.auto_import_dir)
    with session_scope() as session:
        if latest_run(session) is not None:
            logger.info("auto-import skipped: register already has data")
            return
        if not (folder / "agents.csv").exists():
            logger.warning("auto-import skipped: %s has no agents.csv", folder)
            return
        outcome = import_files(session, read_data_dir(folder), settings)
        logger.info("auto-import done from %s: %s", folder, outcome)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            _auto_import(settings)
        except Exception:  # never block start-up on demo data
            logger.exception("auto-import failed")
        yield

    app = FastAPI(title="Fleetwatch API", version="1.0.0", lifespan=lifespan,
                  description="AI agent fleet register – see BUILD_SPEC.md for the business rules.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list,
                       allow_methods=["GET", "POST"], allow_headers=["*"])

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        """Log every request with an id and duration; echo the id back."""
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        started = time.perf_counter()
        response = await call_next(request)
        logger.info("request_id=%s method=%s path=%s status=%d duration_ms=%.1f", request_id,
                    request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        """Hide internals from clients; keep the stack trace in the log."""
        logger.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    app.include_router(router)
    return app


app = create_app()
