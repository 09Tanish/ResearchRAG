from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from researchrag.modules.identity.router import SessionProvider
from researchrag.modules.workspaces.service import Workspaces

from .retrieval import Citation, Question, Result, Source, ask, passage, publish
from .schemas import (
    Collection,
    CollectionInput,
    CreateDocument,
    Document,
    EditDocument,
    Grant,
    Overview,
    Page,
    Permission,
    Visibility,
)
from .service import Library

Limit = Annotated[int, Query(ge=1, le=100)]
Search = Annotated[str, Query(max_length=250)]


def library_router(authenticated: SessionProvider) -> APIRouter:
    router = APIRouter(prefix="/api/v1/workspaces/{wid}", tags=["library"])

    async def scoped(
        wid: UUID,
        request: Request,
        session: Annotated[AsyncSession, Depends(authenticated, scope="function")],
    ) -> Library:
        workspaces = Workspaces(session)
        await workspaces.bind(wid, write=request.method != "GET")
        return Library(session, (await workspaces.current()).role)

    Scoped = Annotated[Library, Depends(scoped)]

    @router.get("/overview")
    async def overview(service: Scoped) -> Overview:
        return await service.overview()

    @router.get("/collections")
    async def collections(
        service: Scoped, cursor: UUID | None = None, limit: Limit = 25, q: Search = ""
    ) -> Page[Collection]:
        return await service.collections(cursor, limit, q)

    @router.post("/collections", status_code=201)
    async def create_collection(body: CollectionInput, service: Scoped) -> Collection:
        return await service.save_collection(body)

    @router.get("/collections/{cid}")
    async def collection(cid: UUID, service: Scoped) -> Collection:
        return await service.collection(cid)

    @router.patch("/collections/{cid}")
    async def rename_collection(
        cid: UUID, body: CollectionInput, service: Scoped
    ) -> Collection:
        return await service.save_collection(body, cid)

    @router.delete("/collections/{cid}", status_code=204)
    async def remove_collection(cid: UUID, service: Scoped) -> None:
        await service.remove_collection(cid)

    @router.get("/documents")
    async def documents(
        service: Scoped,
        cursor: UUID | None = None,
        limit: Limit = 25,
        q: Search = "",
        visibility: Visibility | None = None,
        collection_id: UUID | None = None,
        created_by: UUID | None = None,
    ) -> Page[Document]:
        return await service.documents(
            cursor, limit, q, visibility, collection_id, created_by
        )

    @router.post("/documents", status_code=201)
    async def create_document(body: CreateDocument, service: Scoped) -> Document:
        return await service.create(body)

    @router.get("/documents/{did}")
    async def document(did: UUID, service: Scoped) -> Document:
        return await service.document(did)

    @router.patch("/documents/{did}")
    async def edit(did: UUID, body: EditDocument, service: Scoped) -> Document:
        return await service.edit(did, body)

    @router.delete("/documents/{did}", status_code=204)
    async def delete(did: UUID, service: Scoped) -> None:
        await service.delete(did)

    @router.put("/collections/{cid}/documents/{did}", status_code=204)
    async def assign(cid: UUID, did: UUID, service: Scoped) -> None:
        await service.link(did, cid, True)

    @router.delete("/collections/{cid}/documents/{did}", status_code=204)
    async def unassign(cid: UUID, did: UUID, service: Scoped) -> None:
        await service.link(did, cid, False)

    @router.get("/documents/{did}/permissions")
    async def grants(did: UUID, service: Scoped) -> list[Permission]:
        return await service.grants(did)

    @router.put("/documents/{did}/permissions/{uid}", status_code=204)
    async def grant(did: UUID, uid: UUID, body: Grant, service: Scoped) -> None:
        await service.grant(did, uid, body.permission)

    @router.delete("/documents/{did}/permissions/{uid}", status_code=204)
    async def revoke(did: UUID, uid: UUID, service: Scoped) -> None:
        await service.grant(did, uid, None)

    @router.put("/documents/{did}/content")
    async def index_content(did: UUID, body: Source, service: Scoped) -> dict[str, int]:
        return await publish(service, did, body)

    @router.post("/ask")
    async def answer(body: Question, service: Scoped) -> Result:
        return await ask(service, body)

    @router.get("/documents/{did}/sources/{rev}/{pos}")
    async def source(did: UUID, rev: int, pos: int, service: Scoped) -> Citation:
        return await passage(service, did, rev, pos)

    return router
