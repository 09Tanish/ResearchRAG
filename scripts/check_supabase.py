"""Verify one Supabase role in a read-only transaction."""

import os
import sys

import psycopg


def check(db, role):
    db.execute("SET TRANSACTION READ ONLY")
    expected = role == "rr_release"
    row = db.execute("""
        SELECT current_user, current_database(), rolcanlogin, rolsuper,
               rolbypassrls, rolcreaterole, rolcreatedb, rolinherit,
               pg_has_role(current_user,'rr_migrator','SET'),
               has_schema_privilege(current_user,'rr_auth','USAGE'),
               has_schema_privilege(current_user,'rr','CREATE'),
               has_any_column_privilege(current_user,
                 (SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname='auth' AND c.relname='sessions'),'SELECT')
        FROM pg_roles WHERE rolname=current_user
    """).fetchone()
    if row != (
        role,
        "postgres",
        True,
        False,
        False,
        False,
        False,
        False,
        expected,
        False,
        False,
        False,
    ):
        raise SystemExit(f"{role}: unexpected role privileges or database")
    if expected:
        db.execute("SET LOCAL ROLE rr_migrator")
        if db.execute("""
            SELECT current_user, has_schema_privilege(current_user,'rr','CREATE'),
               has_any_column_privilege(current_user,
                 (SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname='auth' AND c.relname='sessions'),'SELECT'),
                   rr_auth.session_is_active(NULL,NULL)
        """).fetchone() != ("rr_migrator", True, False, False):
            raise SystemExit("Check migration role and session helper")
    if db.execute("SELECT vector_dims('[1,2,3]'::vector)").fetchone() != (3,):
        raise SystemExit("Check pgvector and search path")
    db.rollback()


def main(role):
    if role not in ("researchrag", "rr_release"):
        raise SystemExit("Unknown role")
    password = os.environ.pop("DB_PASSWORD", "")
    if not password:
        raise SystemExit(f"Missing environment secret for {role}")
    stage = "connection"
    try:
        with psycopg.connect(
            host="aws-0-eu-west-1.pooler.supabase.com",
            port=5432,
            dbname="postgres",
            user=role + ".anxxbgbsbftrmpxxthho",
            password=password,
            sslmode="verify-full",
            sslrootcert="apps/backend/src/researchrag/supabase-root-2021.crt",
            connect_timeout=12,
            prepare_threshold=None,
        ) as db:
            stage = "permissions"
            check(db, role)
    except psycopg.Error as exc:
        # Never log raw database errors, connection details or credentials.
        message = str(exc).lower()
        category = next(
            (
                label
                for label in (
                    "password authentication failed",
                    "tenant or user not found",
                    "certificate verify failed",
                    "does not match host",
                    "ssl error",
                    "timeout",
                    "connection refused",
                    "could not translate host name",
                    "permission denied",
                    "does not exist",
                    "circuit breaker",
                )
                if label in message
            ),
            type(exc).__name__,
        )
        raise SystemExit(f"{role} {stage} failed ({category})") from None
    print(f"{role} PASS")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except SystemExit as failure:
        print(f"::error::{failure}")
        raise
