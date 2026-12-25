from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .schemas import Assignable, Member, Workspace


def missing() -> HTTPException:
    return HTTPException(404, "Workspace not found")


def denied() -> HTTPException:
    return HTTPException(403, "Insufficient workspace permissions")


class Workspaces:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def list_visible(self) -> list[Workspace]:
        rows = await self.db.execute(
            text("SELECT * FROM rr.my_workspaces() ORDER BY name,id")
        )
        return [Workspace.model_validate(r) for r in rows.mappings()]

    async def bind(self, wid: UUID, *, write: bool = False) -> None:
        if write:
            # Serialize permission changes before reading membership in a new statement.
            await self.db.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:id,0))"),
                {"id": str(wid)},
            )
        await self.db.execute(
            text("SELECT set_config('rr.workspace',:id,true)"), {"id": str(wid)}
        )

    async def current(self) -> Workspace:
        row = (
            (
                await self.db.execute(
                    text(
                        "SELECT id,name,slug,rr.member_role(id) AS role FROM rr.workspaces WHERE id=rr.scope()"
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise missing()
        return Workspace.model_validate(row)

    async def audit(self, action: str, user: UUID | None = None) -> None:
        await self.db.execute(
            text("""
          INSERT INTO rr.audit_logs(workspace_id,actor_id,action,resource_type,resource_id)
          VALUES(rr.scope(),rr.actor(),:action,:kind,coalesce(CAST(:user AS uuid),rr.scope()))
        """),
            {"action": action, "kind": "member" if user else "workspace", "user": user},
        )

    async def create(self, name: str) -> Workspace:
        wid = uuid4()
        await self.bind(wid)
        await self.db.execute(
            text("""
          INSERT INTO rr.workspaces(id,name,slug,created_by)
          VALUES(rr.scope(),:name,:slug,rr.actor())
        """),
            {"name": name, "slug": wid.hex},
        )
        await self.audit("workspace.created")
        return await self.current()

    async def rename(self, name: str) -> Workspace:
        if (await self.current()).role not in ("owner", "admin"):
            raise denied()
        await self.db.execute(
            text("UPDATE rr.workspaces SET name=:name WHERE id=rr.scope()"),
            {"name": name},
        )
        await self.audit("workspace.renamed")
        return await self.current()

    async def delete(self) -> None:
        if (await self.current()).role != "owner":
            raise denied()
        await self.audit("workspace.deleted")
        if not await self.db.scalar(text("SELECT rr.delete_workspace(rr.scope())")):
            raise missing()

    async def members(self) -> list[Member]:
        await self.current()
        rows = await self.db.execute(
            text("SELECT * FROM rr.member_names() ORDER BY display_name,user_id")
        )
        return [Member.model_validate(r) for r in rows.mappings()]

    async def manage(
        self, uid: UUID, role: Assignable | None, *, adding: bool = False
    ) -> None:
        actor = (await self.current()).role
        if actor not in ("owner", "admin"):
            raise denied()
        args = {"uid": uid, "role": role}
        target = (
            await self.db.execute(
                text("""
            SELECT role,status FROM rr.workspace_members
            WHERE workspace_id=rr.scope() AND user_id=:uid
        """),
                args,
            )
        ).one_or_none()
        if target and target.role == "owner":
            raise denied()
        if actor == "admin" and (
            role == "admin" or (target and target.role == "admin")
        ):
            raise denied()
        active = target is not None and target.status == "active"
        if adding and active:
            raise HTTPException(409, "Already a member")
        if not adding and not active:
            raise HTTPException(404, "Member not found")
        if not target:
            try:
                await self.db.execute(
                    text("""
                    INSERT INTO rr.workspace_members(workspace_id,user_id,role)
                    VALUES(rr.scope(),:uid,:role)
                """),
                    args,
                )
            except IntegrityError as exc:
                if getattr(exc.orig, "sqlstate", None) == "23503":
                    raise HTTPException(404, "Member not found") from None
                raise
        elif role is None:
            await self.db.execute(
                text("""
                UPDATE rr.workspace_members SET status='revoked'
                WHERE workspace_id=rr.scope() AND user_id=:uid
            """),
                args,
            )
        else:
            await self.db.execute(
                text("""
                UPDATE rr.workspace_members SET role=:role,status='active'
                WHERE workspace_id=rr.scope() AND user_id=:uid
            """),
                args,
            )
        action = "added" if adding else "removed" if role is None else "role_changed"
        await self.audit(f"member.{action}", uid)
