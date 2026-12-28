import asyncio
import ssl
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from researchrag.core.config import Settings
from researchrag.core.security import install_security
from researchrag.modules.identity.router import identity_router, session_provider
from researchrag.modules.library.router import library_router
from researchrag.modules.workspaces.router import workspace_router


def create_app() -> FastAPI:
    settings = Settings()
    connect_args = {}
    if settings.database_url:
        url = make_url(settings.database_url.get_secret_value())
        if (url.host or "").endswith(".pooler.supabase.com"):
            connect_args["ssl"] = ssl.create_default_context(
                cafile=str(Path(__file__).with_name("supabase-root-2021.crt"))
            )
    engine = (
        create_async_engine(
            settings.database_url.get_secret_value(),
            connect_args=connect_args,
            pool_pre_ping=True,
            hide_parameters=True,
            pool_size=5,
            max_overflow=2,
            pool_timeout=2,
        )
        if settings.database_url
        else None
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if engine:
                await engine.dispose()

    api = FastAPI(
        title="ResearchRAG",
        lifespan=lifespan,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
    )

    @api.get("/health/live")
    async def live() -> dict[str, Literal["ok"]]:
        return {"status": "ok"}

    @api.get("/health/ready")
    async def ready() -> dict[str, str]:
        unavailable = HTTPException(503, "Dependencies unavailable")
        if not engine or not settings.auth_url:
            raise unavailable
        try:
            async with asyncio.timeout(3):
                async with engine.connect() as connection:
                    await connection.execute(
                        text(
                            "SELECT vector_dims('[1,2]'::vector), EXISTS(SELECT FROM rr.audit_logs), EXISTS(SELECT FROM rr.passages)"
                        )
                    )
                async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                    headers = (
                        {"apikey": settings.auth_api_key.get_secret_value()}
                        if settings.auth_api_key
                        else {}
                    )
                    response = await client.get(
                        f"{settings.auth_url}/health", headers=headers
                    )
                    response.raise_for_status()
        except (OSError, SQLAlchemyError, httpx.HTTPError):
            raise unavailable from None
        return {"status": "ready"}

    install_security(api, settings)
    authenticated = session_provider(settings, engine)
    api.include_router(identity_router(authenticated))
    api.include_router(workspace_router(authenticated))
    api.include_router(library_router(authenticated))
    return api


app = create_app()
