"""Restrict direct grants to live restricted documents, including SQL writes."""

from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION rr.check_grant() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      IF NOT EXISTS (
        SELECT FROM rr.documents d WHERE d.id=NEW.document_id
          AND d.workspace_id=NEW.workspace_id AND d.visibility='restricted'
          AND d.deleted_at IS NULL AND d.created_by<>NEW.user_id
      ) THEN
        RAISE insufficient_privilege;
      END IF;
      RETURN NEW;
    END $$;
    REVOKE ALL ON FUNCTION rr.check_grant() FROM PUBLIC;
    CREATE TRIGGER check_grant BEFORE INSERT OR UPDATE ON rr.document_permissions
      FOR EACH ROW EXECUTE FUNCTION rr.check_grant();
    """)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER check_grant ON rr.document_permissions;
    DROP FUNCTION rr.check_grant();
    """)
