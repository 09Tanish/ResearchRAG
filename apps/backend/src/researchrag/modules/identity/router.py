from collections.abc import AsyncIterator, Callable
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from researchrag.core.config import Settings


def unauthorized() -> HTTPException:
    return HTTPException(
        401,
        "Invalid or expired session",
        headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
    )


def verify(token: str, settings: Settings) -> tuple[UUID, UUID]:
    issuer = settings.jwt_issuer
    algorithm = settings.jwt_algorithm
    if algorithm == "HS256":
        key = settings.jwt_secret.get_secret_value() if settings.jwt_secret else None
        if settings.environment == "production" or not key or len(key.encode()) < 32:
            raise HTTPException(503, "Identity provider unavailable")
    else:
        key = settings.jwt_public_key
    if not issuer or not key:
        raise HTTPException(503, "Identity provider unavailable")
    try:
        if len(token) > 8192:
            raise unauthorized()
        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            issuer=issuer,
            audience="authenticated",
            options={
                "require": ["exp", "iat", "iss", "aud", "sub", "session_id", "role"],
                "strict_aud": True,
            },
        )
        if (
            claims["role"] != "authenticated"
            or claims.get("is_anonymous", False)
            or not isinstance(claims["session_id"], str)
        ):
            raise unauthorized()
        return UUID(claims["sub"]), UUID(claims["session_id"])
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        raise unauthorized() from None


class Profile(BaseModel):
    id: UUID
    display_name: str


class ProfileEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(min_length=1, max_length=80)


SessionProvider = Callable[..., AsyncIterator[AsyncSession]]


def session_provider(settings: Settings, engine: AsyncEngine | None) -> SessionProvider:

    async def authenticated(
        response: Response,
        credentials: Annotated[
            HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
        ],
    ) -> AsyncIterator[AsyncSession]:
        if credentials is None:
            raise unauthorized()
        subject, sid = verify(credentials.credentials, settings)
        if engine is None:
            raise HTTPException(503, "Database unavailable")
        response.headers["Cache-Control"] = "private, no-store"
        async with AsyncSession(engine) as session, session.begin():
            actor = await session.scalar(
                text("SELECT rr.resolve_actor(:subject,:sid)"),
                {"subject": subject, "sid": sid},
            )
            if actor is None:
                raise unauthorized()
            await session.execute(
                text(
                    "SELECT set_config('rr.actor',:actor,true),set_config('rr.workspace','',true)"
                ),
                {"actor": str(actor)},
            )
            yield session

    return authenticated


def identity_router(authenticated: SessionProvider) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["identity"])

    @router.get("/me")
    async def me(session: Annotated[AsyncSession, Depends(authenticated)]) -> Profile:
        row = (
            await session.execute(
                text("SELECT id,display_name FROM rr.users WHERE id=rr.actor()")
            )
        ).one()
        return Profile(id=row.id, display_name=row.display_name)

    @router.patch("/me")
    async def edit(
        body: ProfileEdit, session: Annotated[AsyncSession, Depends(authenticated)]
    ) -> Profile:
        row = (
            await session.execute(
                text(
                    "UPDATE rr.users SET display_name=:name WHERE id=rr.actor() RETURNING id,display_name"
                ),
                {"name": body.display_name},
            )
        ).one()
        return Profile(id=row.id, display_name=row.display_name)

    return router
