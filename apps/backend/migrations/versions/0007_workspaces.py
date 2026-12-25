"""Expose active workspace summaries without opening cross-tenant table access."""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION rr.my_workspaces()
    RETURNS TABLE(id uuid, name varchar, slug varchar, role varchar)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
      SELECT w.id,w.name,w.slug,m.role
      FROM rr.workspace_members m JOIN rr.workspaces w ON w.id=m.workspace_id
      WHERE m.user_id=rr.actor() AND m.status='active' AND w.deleted_at IS NULL
    $$;
    REVOKE ALL ON FUNCTION rr.my_workspaces() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION rr.my_workspaces() TO researchrag;

    CREATE FUNCTION rr.member_names()
    RETURNS TABLE(user_id uuid, display_name varchar, role varchar)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
      SELECT u.id,u.display_name,m.role
      FROM rr.workspace_members m JOIN rr.users u ON u.id=m.user_id
      WHERE m.workspace_id=rr.scope() AND rr.member_role(m.workspace_id) IS NOT NULL
        AND m.status='active'
    $$;
    REVOKE ALL ON FUNCTION rr.member_names() FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION rr.member_names() TO researchrag;
    CREATE POLICY rename_admin ON rr.workspaces FOR UPDATE USING (rr.member_role(id)='admin');
    """)


def downgrade() -> None:
    op.execute("""
    DROP POLICY rename_admin ON rr.workspaces;
    DROP FUNCTION rr.member_names(), rr.my_workspaces();
    """)
