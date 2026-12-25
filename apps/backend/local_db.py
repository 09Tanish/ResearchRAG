"""Run only against the local Compose database."""

import os
import sys
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from psycopg import sql


def main(test: bool) -> None:
    settings = dotenv_values("../../.local.env")
    admin = settings["ADMIN_PASSWORD"]
    runtime = settings["APP_PASSWORD"]
    name = "rr_test_" + uuid4().hex if test else "researchrag"
    url = f"postgresql://postgres:{admin}@127.0.0.1:5432/"
    cfg = Config("alembic.ini")
    with psycopg.connect(url + "postgres", autocommit=True) as root:
        if not root.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='rr_migrator'"
        ).fetchone():
            root.execute("CREATE ROLE rr_migrator NOLOGIN")
        if test:
            root.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with psycopg.connect(url + name) as db:
                db.execute("CREATE EXTENSION IF NOT EXISTS vector")
                db.execute("CREATE SCHEMA IF NOT EXISTS rr AUTHORIZATION rr_migrator")
                if test:
                    db.execute("CREATE SCHEMA auth")
                    db.execute(
                        "CREATE TABLE auth.sessions(id uuid PRIMARY KEY, user_id uuid, not_after timestamptz)"
                    )
                db.execute("GRANT USAGE ON SCHEMA auth TO rr_migrator")
                db.execute(
                    "GRANT SELECT(id,user_id,not_after) ON auth.sessions TO rr_migrator"
                )
                if not db.execute(
                    "SELECT 1 FROM pg_policies WHERE schemaname='auth' AND tablename='sessions' AND policyname='rr_session_lookup'"
                ).fetchone():
                    db.execute(
                        "CREATE POLICY rr_session_lookup ON auth.sessions FOR SELECT TO rr_migrator USING (true)"
                    )
            os.environ["MIGRATION_DATABASE_URL"] = (
                url.replace("postgresql:", "postgresql+psycopg:") + name
            )
            if test:
                command.upgrade(cfg, "0004")
                with psycopg.connect(url + name) as db:
                    db.execute(
                        "INSERT INTO rr.users(auth_subject,display_name) VALUES(gen_random_uuid(),'fixture')"
                    )
                command.upgrade(cfg, "head")
                command.downgrade(cfg, "0004")
            command.upgrade(cfg, "head")
            if test:
                command.check(cfg)
                os.environ["RR_TEST_ADMIN"] = url + name
                os.environ["RR_TEST_APP"] = (
                    f"postgresql://researchrag:{runtime}@127.0.0.1:5432/{name}"
                )
                raise SystemExit(
                    pytest.main(
                        [
                            "-q",
                            "tests/test_database.py",
                            "tests/test_workspaces.py",
                            "tests/test_library.py",
                            "--tb=short",
                        ]
                    )
                )
        finally:
            if test:
                root.execute(
                    sql.SQL("DROP DATABASE {} WITH (FORCE)").format(
                        sql.Identifier(name)
                    )
                )


if __name__ == "__main__":
    main(sys.argv[1] == "test")
