from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession


@asynccontextmanager
async def tenant_session(
    engine: AsyncEngine, user_id: UUID, workspace_id: UUID
) -> AsyncIterator[AsyncSession]:
    """Use only verified internal user IDs. Transaction end clears both settings."""
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        await session.execute(
            text(
                "SELECT set_config('rr.actor', :actor, true), set_config('rr.workspace', :workspace, true)"
            ),
            {"actor": str(user_id), "workspace": str(workspace_id)},
        )
        yield session
