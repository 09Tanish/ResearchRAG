import os
from uuid import UUID, uuid4

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from researchrag.db.session import tenant_session

pytestmark = pytest.mark.skipif(
    "RR_TEST_APP" not in os.environ, reason="run make test-db for isolated PostgreSQL"
)


@pytest.fixture
def actors() -> tuple[UUID, UUID, UUID, UUID, UUID]:
    a, b, c, w, z = (uuid4() for _ in range(5))
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        for u in (a, b, c):
            db.execute(
                "INSERT INTO rr.users(id,auth_subject,display_name) VALUES(%s,gen_random_uuid(),'test')",
                (u,),
            )
    for owner, workspace in ((a, w), (b, z)):
        with connect(owner, workspace) as db:
            db.execute(
                "INSERT INTO rr.workspaces(id,created_by,name,slug) VALUES(%s,%s,'demo',%s)",
                (workspace, owner, str(workspace)),
            )
            db.execute(
                "INSERT INTO rr.workspace_members(workspace_id,user_id,role) VALUES(%s,%s,'viewer')",
                (workspace, c),
            )
            db.execute(
                "INSERT INTO rr.documents(workspace_id,created_by,title,visibility) VALUES(%s,%s,'shared','workspace'),(%s,%s,'secret','private'),(%s,%s,'limited','restricted')",
                (workspace, owner, workspace, owner, workspace, owner),
            )
    return a, b, c, w, z


def connect(actor: UUID, scope: UUID) -> psycopg.Connection[tuple[object, ...]]:
    db = psycopg.connect(os.environ["RR_TEST_APP"])
    db.execute(
        "SELECT set_config('rr.actor',%s,true),set_config('rr.workspace',%s,true)",
        (str(actor), str(scope)),
    )
    return db


type Actors = tuple[UUID, UUID, UUID, UUID, UUID]


def test_upgrade_and_roles() -> None:
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        assert db.execute(
            "SELECT count(*) FROM rr.users WHERE display_name='fixture'"
        ).fetchone() == (1,)
        assert db.execute(
            "SELECT count(*) FROM pg_class WHERE relnamespace='rr'::regnamespace AND relkind='r' AND relrowsecurity AND relowner='rr_migrator'::regrole"
        ).fetchone() == (8,)
    with psycopg.connect(os.environ["RR_TEST_APP"]) as db:
        assert db.execute(
            "SELECT rolsuper,rolbypassrls,pg_has_role('rr_migrator','member') FROM pg_roles WHERE rolname=current_user"
        ).fetchone() == (False, False, False)
        assert db.execute("SELECT * FROM rr.users").fetchall() == []


def test_scope(actors: Actors) -> None:
    a, b, c, w, z = actors
    with connect(b, w) as db:
        for table in (
            "documents",
            "workspaces",
            "workspace_members",
            "collections",
            "collection_documents",
            "audit_logs",
            "document_permissions",
        ):
            assert db.execute(f"SELECT * FROM rr.{table}").fetchall() == []
        assert db.execute("UPDATE rr.documents SET title='bad'").rowcount == 0
    with connect(c, w) as db:
        assert db.execute("SELECT workspace_id,title FROM rr.documents").fetchall() == [
            (w, "shared")
        ]
        assert db.execute("UPDATE rr.workspace_members SET role='owner'").rowcount == 0
    with connect(a, w) as db:
        assert (
            db.execute(
                "UPDATE rr.workspace_members SET status='revoked' WHERE role='owner'"
            ).rowcount
            == 0
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(
                "INSERT INTO rr.documents(workspace_id,created_by,title) VALUES(%s,%s,'bad')",
                (z, a),
            )


def test_grants(actors: Actors) -> None:
    a, _, c, w, _ = actors
    with connect(a, w) as db:
        db.execute(
            "INSERT INTO rr.document_permissions(user_id,workspace_id,document_id,permission) SELECT %s,workspace_id,id,'read' FROM rr.documents WHERE title='limited'",
            (c,),
        )
        db.execute(
            "UPDATE rr.workspace_members SET role='admin' WHERE user_id=%s", (c,)
        )
    with connect(c, w) as db:
        assert db.execute(
            "SELECT title FROM rr.documents ORDER BY title"
        ).fetchall() == [("limited",), ("shared",)]
    with connect(a, w) as db:
        db.execute(
            "UPDATE rr.workspace_members SET status='revoked' WHERE user_id=%s", (c,)
        )
    with connect(c, w) as db:
        assert db.execute("SELECT * FROM rr.documents").fetchall() == []
    with connect(a, w) as db:
        assert db.execute("SELECT * FROM rr.document_permissions").fetchall() == []


def test_links(actors: Actors) -> None:
    a, b, c, w, z = actors
    with connect(b, z) as db:
        db.execute(
            "INSERT INTO rr.collections(workspace_id,created_by,name) VALUES(%s,%s,'foreign')",
            (z, b),
        )
        foreign = db.execute("SELECT id FROM rr.collections").fetchall()[0][0]
    with connect(a, w) as db:
        db.execute(
            "INSERT INTO rr.collections(workspace_id,created_by,name) VALUES(%s,%s,'local')",
            (w, a),
        )
        db.execute(
            "INSERT INTO rr.collection_documents(collection_id,workspace_id,document_id) SELECT c.id,d.workspace_id,d.id FROM rr.collections c CROSS JOIN rr.documents d"
        )
        with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
            db.execute(
                "INSERT INTO rr.collection_documents(collection_id,workspace_id,document_id) SELECT %s,workspace_id,id FROM rr.documents",
                (foreign,),
            )
    with connect(c, w) as db:
        assert len(db.execute("SELECT * FROM rr.collection_documents").fetchall()) == 1


def test_audit(actors: Actors) -> None:
    a, _, c, w, _ = actors
    with connect(a, w) as db:
        db.execute(
            "INSERT INTO rr.audit_logs(workspace_id,actor_id,action,resource_type,resource_id) VALUES(%s,%s,'created','workspace',%s)",
            (w, a, w),
        )
        assert len(db.execute("SELECT * FROM rr.audit_logs").fetchall()) == 1
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
            db.execute("DELETE FROM rr.audit_logs")
    with connect(c, w) as db:
        assert db.execute("SELECT * FROM rr.audit_logs").fetchall() == []


@pytest.mark.anyio
async def test_pool(actors: Actors) -> None:
    a, b, _, w, z = actors
    engine = create_async_engine(
        os.environ["RR_TEST_APP"].replace("postgresql:", "postgresql+asyncpg:"),
        pool_size=1,
        max_overflow=0,
    )
    try:
        for user, workspace in ((a, w), (b, z)):
            async with tenant_session(engine, user, workspace) as session:
                assert (
                    await session.execute(text("SELECT id FROM rr.workspaces"))
                ).scalars().all() == [workspace]
            async with engine.connect() as conn:
                assert (
                    await conn.execute(text("SELECT * FROM rr.documents"))
                ).all() == []
    finally:
        await engine.dispose()


def test_edit_and_delete(actors: Actors) -> None:
    a, _, c, w, _ = actors
    with connect(a, w) as db:
        db.execute(
            "INSERT INTO rr.document_permissions(user_id,workspace_id,document_id,permission) SELECT %s,workspace_id,id,'edit' FROM rr.documents WHERE title='limited'",
            (c,),
        )
    with connect(c, w) as db:
        assert db.execute("UPDATE rr.documents SET title='bad'").rowcount == 0
    with connect(a, w) as db:
        db.execute(
            "UPDATE rr.workspace_members SET role='editor' WHERE user_id=%s", (c,)
        )
    with connect(c, w) as db:
        assert db.execute("UPDATE rr.documents SET title='edited'").rowcount == 1
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
            db.execute("UPDATE rr.documents SET visibility='workspace'")
    with connect(a, w) as db:
        assert db.execute(
            "SELECT rr.delete_doc(id) FROM rr.documents WHERE title='edited'"
        ).fetchone() == (True,)
        assert db.execute("SELECT * FROM rr.document_permissions").fetchall() == []
        assert (
            db.execute("SELECT * FROM rr.documents WHERE title='edited'").fetchall()
            == []
        )


@pytest.mark.anyio
async def test_rollback(actors: Actors) -> None:
    a, _, _, w, _ = actors
    engine = create_async_engine(
        os.environ["RR_TEST_APP"].replace("postgresql:", "postgresql+asyncpg:"),
        pool_size=1,
        max_overflow=0,
    )
    try:
        with pytest.raises(RuntimeError):
            async with tenant_session(engine, a, w) as session:
                await session.execute(text("UPDATE rr.documents SET title='changed'"))
                raise RuntimeError("abort")
        async with engine.connect() as conn:
            assert (await conn.execute(text("SELECT rr.actor(),rr.scope()"))).one() == (
                None,
                None,
            )
        async with tenant_session(engine, a, w) as session:
            assert (
                await session.execute(
                    text("SELECT title FROM rr.documents WHERE title='changed'")
                )
            ).all() == []
    finally:
        await engine.dispose()


def test_delete_scope(actors: Actors) -> None:
    a, b, c, w, z = actors
    with connect(a, w) as db:
        d = db.execute("SELECT id FROM rr.documents WHERE title='shared'").fetchall()[
            0
        ][0]
    for user, scope in ((c, w), (b, z), (b, w), (a, z)):
        with connect(user, scope) as db:
            assert db.execute(
                "SELECT rr.delete_doc(%s),rr.delete_workspace(%s)", (d, w)
            ).fetchone() == (False, False)
    with connect(a, w) as db:
        assert db.execute("SELECT rr.delete_workspace(%s)", (w,)).fetchone() == (True,)
        assert db.execute("SELECT * FROM rr.documents").fetchall() == []


@pytest.mark.anyio
async def test_authenticated_profiles(monkeypatch: pytest.MonkeyPatch) -> None:
    import secrets
    import time

    import jwt
    from httpx import ASGITransport, AsyncClient

    from researchrag.main import create_app

    secret = secrets.token_hex(32)
    monkeypatch.setenv("RESEARCHRAG_ENVIRONMENT", "test")
    monkeypatch.setenv("RESEARCHRAG_JWT_SECRET", secret)
    monkeypatch.setenv("RESEARCHRAG_JWT_ISSUER", "https://identity.example")
    monkeypatch.setenv(
        "RESEARCHRAG_DATABASE_URL",
        os.environ["RR_TEST_APP"].replace("postgresql:", "postgresql+asyncpg:"),
    )

    def headers(subject: UUID, sid: UUID) -> dict[str, str]:
        token = jwt.encode(
            {
                "sub": str(subject),
                "session_id": str(sid),
                "role": "authenticated",
                "aud": "authenticated",
                "iss": "https://identity.example",
                "iat": int(time.time()),
                "exp": int(time.time()) + 300,
            },
            secret,
            algorithm="HS256",
        )
        return {"Authorization": "Bearer " + token}

    a, b, x, y = (uuid4() for _ in range(4))
    with psycopg.connect(os.environ["RR_TEST_ADMIN"], autocommit=True) as admin:
        admin.execute(
            "INSERT INTO auth.sessions(id,user_id) VALUES(%s,%s),(%s,%s)", (x, a, y, b)
        )
        app = create_app()
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            path = "/api/v1/me"
            assert (await client.get(path, headers=headers(a, y))).status_code == 401
            first = await client.get(path, headers=headers(a, x))
            assert (
                first.status_code == 200
                and "no-store" in first.headers["cache-control"]
            )
            assert (
                await client.patch(
                    path, headers=headers(a, x), json={"display_name": "Alice"}
                )
            ).status_code == 200
            other = await client.get(path, headers=headers(b, y))
            assert other.json()["id"] != first.json()["id"]
            assert other.json()["display_name"] != "Alice"
            assert (
                await client.patch(
                    path,
                    headers=headers(b, y),
                    json={"id": first.json()["id"], "display_name": "Bob"},
                )
            ).status_code == 422
            assert (await client.get(path, headers=headers(a, x))).json()[
                "display_name"
            ] == "Alice"
            admin.execute("DELETE FROM auth.sessions WHERE id=%s", (x,))
            assert (await client.get(path, headers=headers(a, x))).status_code == 401


def test_private_grant_blocked_in_database(actors: Actors) -> None:
    a, _, c, w, _ = actors
    with (
        connect(a, w) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        db.transaction(),
    ):
        db.execute(
            "INSERT INTO rr.document_permissions(user_id,workspace_id,document_id,permission) SELECT %s,workspace_id,id,'read' FROM rr.documents WHERE title='secret'",
            (c,),
        )


def test_private_session_guard() -> None:
    subject, sid = uuid4(), uuid4()
    with psycopg.connect(os.environ["RR_TEST_ADMIN"]) as db:
        db.execute(
            "INSERT INTO auth.sessions(id,user_id,not_after) VALUES(%s,%s,now())",
            (sid, subject),
        )
        assert db.execute(
            "SELECT has_any_column_privilege('rr_migrator','auth.sessions','SELECT')"
        ).fetchone() == (False,)
        db.execute("SET LOCAL ROLE rr_migrator")
        assert db.execute(
            "SELECT rr_auth.session_is_active(%s,%s),rr_auth.session_is_active(NULL,NULL)",
            (subject, sid),
        ).fetchone() == (False, False)
        assert db.execute(
            "SELECT rr.resolve_actor(%s,%s)", (subject, sid)
        ).fetchone() == (None,)
    with (
        psycopg.connect(os.environ["RR_TEST_APP"]) as app,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        app.execute("SELECT rr_auth.session_is_active(NULL,NULL)")
