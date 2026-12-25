from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("SELECT vector_dims('[1,2]'::vector)")


def downgrade() -> None:
    pass
