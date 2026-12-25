"""Keep the recipient of each explicit permission change in the same workspace."""

from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE rr.audit_logs ADD COLUMN recipient_id uuid,
      ADD CONSTRAINT audit_recipient_member FOREIGN KEY (workspace_id, recipient_id)
      REFERENCES rr.workspace_members(workspace_id, user_id);
    GRANT INSERT(recipient_id) ON rr.audit_logs TO researchrag;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE rr.audit_logs DROP COLUMN recipient_id")
