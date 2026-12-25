"""Map a verified GoTrue session to its stable internal profile."""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION rr.resolve_actor(subject_id uuid, sid uuid) RETURNS uuid
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    DECLARE actor_id uuid;
    BEGIN
      IF NOT EXISTS (SELECT FROM auth.sessions WHERE id=sid AND user_id=subject_id
        AND (not_after IS NULL OR not_after > now())) THEN
        RETURN NULL;
      END IF;
      SELECT id INTO actor_id FROM rr.users WHERE auth_subject=subject_id;
      IF actor_id IS NULL THEN
        INSERT INTO rr.users(auth_subject,display_name) VALUES(subject_id,'Researcher')
          ON CONFLICT(auth_subject) DO NOTHING;
        SELECT id INTO actor_id FROM rr.users WHERE auth_subject=subject_id;
      END IF;
      RETURN actor_id;
    END $$;
    REVOKE ALL ON FUNCTION rr.resolve_actor(uuid,uuid) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION rr.resolve_actor(uuid,uuid) TO researchrag;
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION rr.resolve_actor(uuid,uuid)")
