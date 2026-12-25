import os
from uuid import uuid4

import psycopg
import pytest

from .support import Suite, base, create
from .support import pytestmark as database_marks

pytestmark = database_marks


async def test_isolation(suite: Suite) -> None:
    client, (a, b, c, _) = suite
    w = await create(client, a)
    z = await create(client, b)
    assert (await client.get(base)).status_code == 401
    assert (await client.get(base, headers=c[1])).json() == []
    assert (await client.get(base, headers=a[1])).json() == [
        (await client.get(w, headers=a[1])).json()
    ]
    for method, path, body in [
        ("GET", w, None),
        ("GET", w + "/members", None),
        ("PATCH", w, {"name": "bad"}),
        ("DELETE", w, None),
        ("POST", w + "/members", {"user_id": c[0], "role": "admin"}),
        ("PATCH", w + "/members/" + a[0], {"role": "viewer"}),
        ("DELETE", w + "/members/" + a[0], None),
    ]:
        res = await client.request(
            method, path, headers=b[1] | {"X-Workspace-Id": z.split("/")[-1]}, json=body
        )
        assert res.status_code == 404 and res.json() == {
            "detail": "Workspace not found"
        }
    assert (
        await client.post(base, headers=a[1], json={"name": " ", "created_by": b[0]})
    ).status_code == 422


async def test_roles(suite: Suite) -> None:
    client, (owner, admin, editor, viewer) = suite
    w = await create(client, owner)
    members = w + "/members"
    for user, role in [(admin, "admin"), (editor, "editor"), (viewer, "viewer")]:
        body = {"user_id": user[0], "role": role}
        assert (
            await client.post(members, headers=owner[1], json=body)
        ).status_code == 204
        assert (
            await client.post(members, headers=owner[1], json=body)
        ).status_code == 409
    assert (
        await client.patch(w, headers=admin[1], json={"name": "new"})
    ).status_code == 200
    assert (await client.delete(w, headers=admin[1])).status_code == 403
    for user in (viewer, editor):
        assert len((await client.get(members, headers=user[1])).json()) == 4
        assert (
            await client.patch(w, headers=user[1], json={"name": "bad"})
        ).status_code == 403
        assert (
            await client.delete(members + "/" + editor[0], headers=user[1])
        ).status_code == 403
        assert (
            await client.patch(
                members + "/" + user[0], headers=user[1], json={"role": "admin"}
            )
        ).status_code == 403
    for actor in (admin, owner):
        assert (
            await client.delete(members + "/" + owner[0], headers=actor[1])
        ).status_code == 403
        assert (
            await client.patch(
                members + "/" + owner[0], headers=actor[1], json={"role": "viewer"}
            )
        ).status_code == 403
    assert (
        await client.delete(members + "/" + admin[0], headers=admin[1])
    ).status_code == 403
    assert (
        await client.patch(
            members + "/" + viewer[0], headers=admin[1], json={"role": "admin"}
        )
    ).status_code == 403
    assert (
        await client.patch(
            members + "/" + viewer[0], headers=owner[1], json={"role": "owner"}
        )
    ).status_code == 422
    assert (
        await client.patch(
            members + "/" + viewer[0], headers=admin[1], json={"role": "editor"}
        )
    ).status_code == 204
    assert (
        await client.post(
            members, headers=owner[1], json={"user_id": str(uuid4()), "role": "editor"}
        )
    ).status_code == 404


async def test_revocation_and_audit(suite: Suite) -> None:
    client, (a, b, _, _) = suite
    w = await create(client, a)
    z = await create(client, b)
    path = w + "/members"
    body = {"user_id": b[0], "role": "admin"}
    assert (await client.post(path, headers=a[1], json=body)).status_code == 204
    assert len((await client.get(base, headers=b[1])).json()) == 2
    assert (
        await client.patch(w, headers=b[1], json={"name": "renamed"})
    ).status_code == 200
    assert (
        await client.patch(path + "/" + b[0], headers=a[1], json={"role": "viewer"})
    ).status_code == 204
    assert (
        await client.patch(w, headers=b[1], json={"name": "blocked"})
    ).status_code == 403
    assert (await client.delete(path + "/" + b[0], headers=a[1])).status_code == 204
    assert (await client.get(path, headers=b[1])).status_code == 404
    assert (await client.get(base, headers=b[1])).json() == [
        (await client.get(z, headers=b[1])).json()
    ]
    assert (await client.post(path, headers=a[1], json=body)).status_code == 204
    assert (await client.delete(w, headers=a[1])).status_code == 204
    assert (await client.get(w, headers=b[1])).status_code == 404
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        events = db.execute(
            "SELECT action,actor_id::text FROM rr.audit_logs WHERE workspace_id=%s ORDER BY created_at",
            (w.split("/")[-1],),
        ).fetchall()
        assert events == [
            (event, b[0] if event == "workspace.renamed" else a[0])
            for event in (
                "workspace.created",
                "member.added",
                "workspace.renamed",
                "member.role_changed",
                "member.removed",
                "member.added",
                "workspace.deleted",
            )
        ]


async def test_audit_failure_rolls_back_creation(
    suite: Suite, monkeypatch: pytest.MonkeyPatch
) -> None:
    from researchrag.modules.workspaces.service import Workspaces

    client, (actor, *_) = suite

    async def fail(self: Workspaces, action: str) -> None:
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(Workspaces, "audit", fail)
    response = await client.post(base, headers=actor[1], json={"name": "Rollback"})
    assert response.status_code == 500
    assert "audit unavailable" not in response.text
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        for table, column in (
            ("workspaces", "created_by"),
            ("workspace_members", "user_id"),
            ("audit_logs", "actor_id"),
        ):
            assert db.execute(
                f"SELECT count(*) FROM rr.{table} WHERE {column}=%s", (actor[0],)
            ).fetchone() == (0,)
