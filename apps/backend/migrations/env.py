import os

from alembic import context
from sqlalchemy import create_engine

from researchrag.db.models import Base

engine = create_engine(os.environ["MIGRATION_DATABASE_URL"], hide_parameters=True)
with engine.begin() as conn:
    conn.exec_driver_sql("SET LOCAL ROLE rr_migrator")
    context.configure(
        connection=conn,
        target_metadata=Base.metadata,
        version_table_schema="rr",
        include_schemas=True,
        include_name=lambda name, kind, parents: kind != "schema" or name == "rr",
    )
    with context.begin_transaction():
        context.run_migrations()
