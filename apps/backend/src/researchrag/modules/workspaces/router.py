from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from researchrag.modules.identity.router import SessionProvider

from .schemas import AddMember, ChangeRole, Member, Name, Workspace
from .service import Workspaces


def workspace_router(authenticated: SessionProvider) -> APIRouter:
    router = APIRouter(prefix="/api/v1/workspaces", tags=["workspaces"])
    Session = Annotated[AsyncSession, Depends(authenticated, scope="function")]

    async def scoped(wid: UUID, request: Request, session: Session) -> Workspaces:
        service = Workspaces(session)
        await service.bind(wid, write=request.method != "GET")
        return service

    Scoped = Annotated[Workspaces, Depends(scoped)]

    @router.get("")
    async def visible(session: Session) -> list[Workspace]:
        return await Workspaces(session).list_visible()

    @router.post("", status_code=201)
    async def create(body: Name, session: Session) -> Workspace:
        return await Workspaces(session).create(body.name)

    @router.get("/{wid}")
    async def get(service: Scoped) -> Workspace:
        return await service.current()

    @router.patch("/{wid}")
    async def rename(body: Name, service: Scoped) -> Workspace:
        return await service.rename(body.name)

    @router.delete("/{wid}", status_code=204)
    async def delete(service: Scoped) -> None:
        await service.delete()

    @router.get("/{wid}/members")
    async def members(service: Scoped) -> list[Member]:
        return await service.members()

    @router.post("/{wid}/members", status_code=204)
    async def add(body: AddMember, service: Scoped) -> None:
        await service.manage(body.user_id, body.role, adding=True)

    @router.patch("/{wid}/members/{uid}", status_code=204)
    async def change(uid: UUID, body: ChangeRole, service: Scoped) -> None:
        await service.manage(uid, body.role)

    @router.delete("/{wid}/members/{uid}", status_code=204)
    async def remove(uid: UUID, service: Scoped) -> None:
        await service.manage(uid, None)

    return router
