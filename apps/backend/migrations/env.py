import os
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from researchrag.db.models import Base


def run(conn):
    conn.exec_driver_sql("SET LOCAL ROLE rr_migrator")
    context.configure(
        connection=conn,
        target_metadata=Base.metadata,
        version_table_schema="rr",
        include_schemas=True,
        # Native pgvector and expression index managed by SQL migration 0011.
        include_object=lambda obj, name, kind, reflected, compare: (
            not (kind == "table" and name == "passages")
        ),
        include_name=lambda name, kind, parents: (
            (kind != "schema" or name == "rr")
            and (kind != "table" or name != "passages")
        ),
    )
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is None:
    url = make_url(os.environ["MIGRATION_DATABASE_URL"])
    if (url.host or "").endswith(".pooler.supabase.com"):
        url = url.update_query_dict(
            {
                "sslmode": "verify-full",
                "sslrootcert": str(
                    Path(__file__).resolve().parents[1]
                    / "src/researchrag/supabase-root-2021.crt"
                ),
            }
        )
    engine = create_engine(url, hide_parameters=True)
    with engine.begin() as conn:
        run(conn)
else:
    run(connection)
