from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import articles, auth, billing, cloud_platform, health, intelligence, jobs, publishing, system
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    import logging
    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        init_db()
    except Exception as exc:
        logging.getLogger("app.main").warning("Database init deferred: %s", exc)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_ctx.set(rid)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            request_id_ctx.reset(token)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(articles.router)
    app.include_router(jobs.router)
    app.include_router(intelligence.router)
    app.include_router(publishing.router)
    app.include_router(billing.router)
    app.include_router(system.router)
    app.include_router(cloud_platform.router)
    return app


app = create_app()
