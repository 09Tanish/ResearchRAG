from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .schemas import (
    Access,
    Collection,
    CollectionInput,
    CreateDocument,
    Document,
    EditDocument,
    Overview,
    Page,
    Permission,
    Recent,
    Visibility,
)


def missing() -> HTTPException:
    return HTTPException(404, "Resource not found")


def denied() -> HTTPException:
    return HTTPException(403, "Insufficient permissions")


# Readable links and grants are themselves filtered by PostgreSQL policies.
DOCUMENTS = """
SELECT d.id,d.title,d.created_by,d.created_at,d.visibility,d.status,
  (d.created_by=rr.actor() AND :writer) AS can_manage,
  (:writer AND (d.created_by=rr.actor() OR (d.visibility='restricted' AND EXISTS (
    SELECT FROM rr.document_permissions p
    WHERE p.workspace_id=d.workspace_id AND p.document_id=d.id
    AND p.user_id=rr.actor() AND p.permission='edit'
  )))) AS can_edit,
  ARRAY(SELECT l.collection_id FROM rr.collection_documents l
        WHERE l.workspace_id=d.workspace_id AND l.document_id=d.id ORDER BY l.collection_id) AS collection_ids
FROM rr.documents d WHERE d.workspace_id=rr.scope() AND d.deleted_at IS NULL
"""


class Library:
    def __init__(self, db: AsyncSession, role: str):
        self.db = db
        self.writer = role in ("owner", "admin", "editor")

    def require_writer(self) -> None:
        if not self.writer:
            raise denied()

    async def audit(self, event: str, rid: UUID, recipient: UUID | None = None) -> None:
        await self.db.execute(
            text("""
          INSERT INTO rr.audit_logs(workspace_id,actor_id,action,resource_type,resource_id,recipient_id)
          VALUES(rr.scope(),rr.actor(),:event,:kind,:rid,:recipient)
        """),
            {
                "event": event,
                "kind": event.split(".")[0],
                "rid": rid,
                "recipient": recipient,
            },
        )

    async def collection(self, cid: UUID) -> Collection:
        row = (
            (
                await self.db.execute(
                    text(
                        "SELECT * FROM rr.collections WHERE workspace_id=rr.scope() AND id=:cid"
                    ),
                    {"cid": cid},
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise missing()
        return Collection.model_validate(row)

    async def collections(
        self, cursor: UUID | None, limit: int, q: str
    ) -> Page[Collection]:
        rows = await self.db.execute(
            text("""
          SELECT * FROM rr.collections WHERE workspace_id=rr.scope()
          AND (CAST(:cursor AS uuid) IS NULL OR id>:cursor)
          AND strpos(lower(name),lower(:q))>0 ORDER BY id LIMIT :size
        """),
            {"cursor": cursor, "q": q, "size": limit + 1},
        )
        items = [Collection.model_validate(r) for r in rows.mappings()]
        return Page[Collection](
            items=items[:limit],
            next_cursor=items[limit - 1].id if len(items) > limit else None,
        )

    async def save_collection(
        self, body: CollectionInput, cid: UUID | None = None
    ) -> Collection:
        self.require_writer()
        args = body.model_dump()
        if cid is None:
            created = (
                await self.db.execute(
                    text("""
                INSERT INTO rr.collections(workspace_id,created_by,name,description)
                VALUES(rr.scope(),rr.actor(),:name,:description) RETURNING id
            """),
                    args,
                )
            ).scalar_one()
            await self.audit("collection.created", created)
            return await self.collection(created)
        current = await self.collection(cid)
        if "description" not in body.model_fields_set:
            args["description"] = current.description
        await self.db.execute(
            text("""
            UPDATE rr.collections SET name=:name,description=:description
            WHERE workspace_id=rr.scope() AND id=:cid
        """),
            args | {"cid": cid},
        )
        await self.audit("collection.updated", cid)
        return await self.collection(cid)

    async def remove_collection(self, cid: UUID) -> None:
        self.require_writer()
        await self.collection(cid)
        await self.db.execute(
            text(
                "DELETE FROM rr.collections WHERE workspace_id=rr.scope() AND id=:cid"
            ),
            {"cid": cid},
        )
        await self.audit("collection.deleted", cid)

    async def documents(
        self,
        cursor: UUID | None,
        limit: int,
        q: str,
        visibility: Visibility | None,
        collection_id: UUID | None,
        created_by: UUID | None,
    ) -> Page[Document]:
        if collection_id:
            await self.collection(collection_id)
        rows = await self.db.execute(
            text(
                DOCUMENTS
                + """
            AND (CAST(:cursor AS uuid) IS NULL OR d.id>:cursor)
            AND (CAST(:creator AS uuid) IS NULL OR d.created_by=:creator)
            AND (CAST(:visibility AS text) IS NULL OR d.visibility=:visibility)
            AND strpos(lower(d.title),lower(:q))>0
            AND (CAST(:cid AS uuid) IS NULL OR EXISTS (
                SELECT FROM rr.collection_documents l WHERE l.document_id=d.id
                AND l.workspace_id=d.workspace_id AND l.collection_id=:cid))
            ORDER BY d.id LIMIT :size
        """
            ),
            {
                "cursor": cursor,
                "creator": created_by,
                "visibility": visibility,
                "q": q,
                "cid": collection_id,
                "size": limit + 1,
                "writer": self.writer,
            },
        )
        items = [Document.model_validate(r) for r in rows.mappings()]
        return Page[Document](
            items=items[:limit],
            next_cursor=items[limit - 1].id if len(items) > limit else None,
        )

    async def document(self, did: UUID, *, manage: bool = False) -> Document:
        row = (
            (
                await self.db.execute(
                    text(DOCUMENTS + " AND d.id=:did"),
                    {"did": did, "writer": self.writer},
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise missing()
        doc = Document.model_validate(row)
        if manage and not doc.can_manage:
            raise denied()
        return doc

    async def create(self, body: CreateDocument) -> Document:
        self.require_writer()
        did = (
            await self.db.execute(
                text("""
          INSERT INTO rr.documents(workspace_id,created_by,title,visibility)
          VALUES(rr.scope(),rr.actor(),:title,:visibility) RETURNING id
        """),
                body.model_dump(),
            )
        ).scalar_one()
        await self.audit("document.created", did)
        return await self.document(did)

    async def edit(self, did: UUID, body: EditDocument) -> Document:
        doc = await self.document(did, manage=body.visibility is not None)
        if not doc.can_edit:
            raise denied()
        await self.db.execute(
            text("""
            UPDATE rr.documents SET title=:title,visibility=:visibility WHERE workspace_id=rr.scope() AND id=:did
        """),
            {
                "did": did,
                "title": body.title or doc.title,
                "visibility": body.visibility or doc.visibility,
            },
        )
        if body.visibility and doc.visibility != body.visibility:
            await self.audit("document.visibility_changed", did)
        if body.title:
            await self.audit("document.renamed", did)
        return await self.document(did)

    async def delete(self, did: UUID) -> None:
        await self.document(did, manage=True)
        if not await self.db.scalar(text("SELECT rr.delete_doc(:did)"), {"did": did}):
            raise missing()
        await self.audit("document.deleted", did)

    async def link(self, did: UUID, cid: UUID, add: bool) -> None:
        await self.document(did, manage=True)
        await self.collection(cid)
        query = (
            """INSERT INTO rr.collection_documents(workspace_id,document_id,collection_id)
            VALUES(rr.scope(),:did,:cid) ON CONFLICT DO NOTHING"""
            if add
            else """
            DELETE FROM rr.collection_documents WHERE workspace_id=rr.scope()
            AND document_id=:did AND collection_id=:cid"""
        )
        changed = await self.db.scalar(
            text(query + " RETURNING document_id"), {"did": did, "cid": cid}
        )
        if changed:
            await self.audit("document.linked" if add else "document.unlinked", did)

    async def grants(self, did: UUID) -> list[Permission]:
        await self.document(did, manage=True)
        rows = await self.db.execute(
            text("""
            SELECT user_id,permission FROM rr.document_permissions
            WHERE workspace_id=rr.scope() AND document_id=:did ORDER BY user_id
        """),
            {"did": did},
        )
        return [Permission.model_validate(r) for r in rows.mappings()]

    async def grant(self, did: UUID, uid: UUID, permission: Access | None) -> None:
        doc = await self.document(did, manage=True)
        if doc.visibility != "restricted" or doc.created_by == uid:
            raise HTTPException(409, "Choose another member and a restricted document")
        args = {"did": did, "uid": uid, "permission": permission}
        if permission is None:
            removed = await self.db.scalar(
                text("""
              DELETE FROM rr.document_permissions WHERE workspace_id=rr.scope()
              AND document_id=:did AND user_id=:uid RETURNING user_id
            """),
                args,
            )
            if removed:
                await self.audit("document.revoked", did, uid)
            return
        role = await self.db.scalar(
            text("""
            SELECT role FROM rr.workspace_members WHERE workspace_id=rr.scope()
            AND user_id=:uid AND status='active'
        """),
            args,
        )
        if not role:
            raise missing()
        if role == "viewer" and permission == "edit":
            raise HTTPException(409, "Viewer role permits read access only")
        await self.db.execute(
            text("""
          INSERT INTO rr.document_permissions(workspace_id,document_id,user_id,permission)
          VALUES(rr.scope(),:did,:uid,:permission)
          ON CONFLICT(workspace_id,document_id,user_id) DO UPDATE SET permission=excluded.permission
        """),
            args,
        )
        await self.audit("document.granted_" + permission, did, uid)

    async def overview(self) -> Overview:
        # Use the authenticated session so private drafts never contribute to totals.
        counts = (
            (
                await self.db.execute(
                    text("""
            SELECT
              (SELECT count(*) FROM rr.documents WHERE workspace_id=rr.scope() AND deleted_at IS NULL) AS documents,
              (SELECT count(*) FROM rr.collections WHERE workspace_id=rr.scope()) AS collections,
              (SELECT count(*) FROM rr.workspace_members WHERE workspace_id=rr.scope() AND status='active') AS members
        """)
                )
            )
            .mappings()
            .one()
        )
        rows = await self.db.execute(
            text("""
            SELECT id,title,visibility,created_at FROM rr.documents
            WHERE workspace_id=rr.scope() AND deleted_at IS NULL
            ORDER BY created_at DESC,id DESC LIMIT 6
        """)
        )
        return Overview(
            **counts, recent=[Recent.model_validate(r) for r in rows.mappings()]
        )
