"""Manual first installation and repeatable, scoped isolation checks."""

import os
import sys
from pathlib import Path
from uuid import uuid4

import psycopg
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import SQLAlchemyError

BACKEND = Path(__file__).resolve().parents[1] / "apps/backend"
TABLES = {
    "users",
    "workspaces",
    "workspace_members",
    "collections",
    "collection_documents",
    "documents",
    "document_permissions",
    "audit_logs",
    "passages",
}


def require(ok, label):
    if not ok:
        raise SystemExit(label)


def validate_schema(conn):
    require(
        conn.exec_driver_sql("SELECT version_num FROM rr.alembic_version").all()
        == [("0011",)],
        "Unexpected revision",
    )
    rows = conn.exec_driver_sql("""
        SELECT relname, relrowsecurity, relowner='rr_migrator'::regrole,
               EXISTS(SELECT FROM pg_policy WHERE polrelid=c.oid)
        FROM pg_class c WHERE relnamespace='rr'::regnamespace
        AND relkind IN ('r','p') AND relname <> 'alembic_version'
    """).all()
    require(
        {r[0] for r in rows} == TABLES and all(all(r[1:]) for r in rows),
        "Table owner, RLS or policy mismatch",
    )
    require(
        conn.exec_driver_sql("SELECT rr.resolve_actor(NULL,NULL) IS NULL").scalar_one(),
        "Session rejection failed",
    )


def migrate(url):
    engine = create_engine(url, hide_parameters=True)
    with engine.begin() as conn:
        conn.exec_driver_sql("SET LOCAL lock_timeout='5s'")
        conn.exec_driver_sql("SET LOCAL statement_timeout='45s'")
        conn.exec_driver_sql("SET LOCAL ROLE rr_migrator")
        require(
            conn.exec_driver_sql(
                "SELECT pg_try_advisory_xact_lock(70515610)"
            ).scalar_one(),
            "Migration already running",
        )
        if conn.exec_driver_sql(
            "SELECT to_regclass('rr.alembic_version') IS NULL"
        ).scalar_one():
            require(
                conn.exec_driver_sql("""
                SELECT NOT EXISTS (SELECT FROM pg_class WHERE relnamespace='rr'::regnamespace)
                AND NOT EXISTS (SELECT FROM pg_proc WHERE pronamespace='rr'::regnamespace)
            """).scalar_one(),
                "Unversioned schema contains objects",
            )
        else:
            require(
                conn.exec_driver_sql("SELECT version_num FROM rr.alembic_version").all()
                in ([("0010",)], [("0011",)]),
                "Unsupported starting revision",
            )
        cfg = Config(str(BACKEND / "alembic.ini"))
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0011")
        validate_schema(conn)
    with engine.connect() as conn:
        conn.exec_driver_sql("SET LOCAL ROLE rr_migrator")
        validate_schema(conn)
    engine.dispose()


def bind(db, actor, workspace):
    db.execute(
        "SELECT set_config('rr.actor',%s,true),set_config('rr.workspace',%s,true)",
        (str(actor), str(workspace)),
    )


def probe(db, users):
    require(
        db.execute(
            "SELECT current_user,rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        == ("researchrag", False, False),
        "Unsafe runtime identity",
    )
    require(
        db.execute(
            "SELECT count(*) FROM pg_class WHERE relnamespace='rr'::regnamespace AND relkind='r' AND row_security_active(oid)"
        ).fetchone()
        == (len(TABLES),),
        "Runtime RLS inactive",
    )
    a, b = users
    w, z = uuid4(), uuid4()
    for actor, workspace in [(a, w), (b, z)]:
        bind(db, actor, workspace)
        db.execute(
            "INSERT INTO rr.workspaces(id,created_by,name,slug) VALUES(%s,%s,'probe',%s)",
            (workspace, actor, str(workspace)),
        )
        db.execute(
            "INSERT INTO rr.documents(workspace_id,created_by,title,visibility) VALUES(%s,%s,'probe','workspace')",
            (workspace, actor),
        )
        db.execute(
            """
            INSERT INTO rr.passages(workspace_id,document_id,revision,position,content,model,embedding)
            SELECT workspace_id,id,1,0,'probe','probe',array_fill(1::real,ARRAY[384])::vector
            FROM rr.documents WHERE workspace_id=%s
        """,
            (workspace,),
        )
    for actor, own, other in [(a, w, z), (b, z, w)]:
        bind(db, actor, own)
        require(
            db.execute(
                "SELECT workspace_id FROM rr.documents WHERE workspace_id IN (%s,%s)",
                (w, z),
            ).fetchall()
            == [(own,)],
            "Owner visibility mismatch",
        )
        require(
            db.execute("SELECT id FROM rr.my_workspaces()").fetchall() == [(own,)],
            "Workspace listing mismatch",
        )
        require(
            db.execute(
                "SELECT workspace_id FROM rr.passages WHERE workspace_id IN (%s,%s)",
                (w, z),
            ).fetchall()
            == [(own,)],
            "Passage visibility mismatch",
        )
        bind(db, actor, other)
        for table in ("workspaces", "workspace_members", "documents", "passages"):
            key = "id" if table == "workspaces" else "workspace_id"
            require(
                db.execute(
                    f"SELECT 1 FROM rr.{table} WHERE {key}=%s", (other,)
                ).fetchone()
                is None,
                "Cross-workspace read",
            )
        require(
            db.execute(
                "UPDATE rr.documents SET title='blocked' WHERE workspace_id=%s",
                (other,),
            ).rowcount
            == 0,
            "Cross-workspace update",
        )
        try:
            with db.transaction():
                db.execute(
                    "INSERT INTO rr.documents(workspace_id,created_by,title,visibility) VALUES(%s,%s,'blocked','workspace')",
                    (other, actor),
                )
        except psycopg.errors.InsufficientPrivilege:
            pass
        else:
            raise SystemExit("Cross-workspace insert")
    bind(db, "", "")
    require(
        db.execute(
            "SELECT 1 FROM rr.documents WHERE workspace_id IN (%s,%s)", (w, z)
        ).fetchone()
        is None,
        "Missing actor exposed documents",
    )


def isolation(admin, db):
    ids = [(uuid4(), uuid4()) for _ in range(2)]
    with admin.transaction():
        admin.execute("SET LOCAL ROLE rr_migrator")
        for pair in ids:
            admin.execute(
                "INSERT INTO rr.users(id,auth_subject,display_name) VALUES(%s,%s,'isolation probe')",
                pair,
            )
    try:
        with db.transaction(force_rollback=True):
            probe(db, [pair[0] for pair in ids])
    finally:
        with admin.transaction():
            admin.execute("SET LOCAL ROLE rr_migrator")
            for pair in ids:
                require(
                    admin.execute(
                        "DELETE FROM rr.users WHERE id=%s AND auth_subject=%s", pair
                    ).rowcount
                    == 1,
                    "Profile cleanup failed",
                )
    with admin.transaction():
        admin.execute("SET LOCAL ROLE rr_migrator")
        require(
            admin.execute(
                "SELECT 1 FROM rr.users WHERE id IN (%s,%s)", (ids[0][0], ids[1][0])
            ).fetchone()
            is None,
            "Cleanup verification failed",
        )


def target(role, secret):
    password = os.environ.pop(secret, "")
    require(password, "Missing environment secret")
    return URL.create(
        "postgresql+psycopg",
        username=role + ".anxxbgbsbftrmpxxthho",
        password=password,
        host="aws-0-eu-west-1.pooler.supabase.com",
        port=5432,
        database="postgres",
        query={
            "sslmode": "verify-full",
            "sslrootcert": str(BACKEND / "src/researchrag/supabase-root-2021.crt"),
            "connect_timeout": "12",
        },
    )


def connect(url):
    return psycopg.connect(
        **url.translate_connect_args(username="user", database="dbname"),
        **url.query,
        prepare_threshold=None,
    )


if __name__ == "__main__":
    try:
        release = target("rr_release", "RR_RELEASE_PASSWORD")
        if sys.argv[1:] == ["apply"]:
            migrate(release)
        elif sys.argv[1:] == ["verify"]:
            with (
                connect(release) as admin,
                connect(target("researchrag", "RR_RUNTIME_PASSWORD")) as db,
            ):
                isolation(admin, db)
        else:
            raise SystemExit("Unknown operation")
    except (SQLAlchemyError, psycopg.Error) as exc:
        cause = getattr(exc, "orig", exc)
        sys.exit(
            f"::error::Database check failed ({type(cause).__name__}, SQLSTATE {getattr(cause, 'sqlstate', None)})"
        )
    except SystemExit as exc:
        sys.exit(f"::error::{exc}")
