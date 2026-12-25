"""Restrict the resolver to the private session predicate."""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.execute("SELECT rr_auth.session_is_active(NULL::uuid,NULL::uuid)")
    op.execute("""
    CREATE OR REPLACE FUNCTION rr.resolve_actor(subject_id uuid, sid uuid) RETURNS uuid
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    DECLARE actor_id uuid;
    BEGIN
      IF rr_auth.session_is_active(subject_id,sid) IS NOT TRUE THEN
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
    """)


def downgrade() -> None:
    op.execute("""
    CREATE OR REPLACE FUNCTION rr.resolve_actor(subject_id uuid, sid uuid) RETURNS uuid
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
    """)
