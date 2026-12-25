from alembic import op

revision = "0005"
down_revision = "0004"
tables = [
    "users",
    "workspaces",
    "workspace_members",
    "collections",
    "documents",
    "collection_documents",
    "document_permissions",
    "audit_logs",
]


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION rr.actor() RETURNS uuid LANGUAGE sql STABLE AS
    $$ SELECT nullif(current_setting('rr.actor',true),'')::uuid $$;
    CREATE FUNCTION rr.scope() RETURNS uuid LANGUAGE sql STABLE AS
    $$ SELECT nullif(current_setting('rr.workspace',true),'')::uuid $$;

    CREATE FUNCTION rr.member_role(w uuid) RETURNS text
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
      SELECT m.role FROM rr.workspace_members m JOIN rr.workspaces s ON s.id=m.workspace_id
      WHERE m.workspace_id=w AND m.user_id=rr.actor() AND m.status='active'
        AND s.deleted_at IS NULL AND w=rr.scope()
    $$;

    CREATE FUNCTION rr.owns_doc(d uuid) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
      SELECT EXISTS (SELECT FROM rr.documents WHERE id=d AND workspace_id=rr.scope()
        AND created_by=rr.actor() AND deleted_at IS NULL AND rr.member_role(workspace_id) IS NOT NULL)
    $$;

    CREATE FUNCTION rr.add_owner() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      INSERT INTO rr.workspace_members(workspace_id,user_id,role)
      VALUES(NEW.id,NEW.created_by,'owner');
      RETURN NEW;
    END $$;
    CREATE TRIGGER add_owner AFTER INSERT ON rr.workspaces FOR EACH ROW EXECUTE FUNCTION rr.add_owner();

    CREATE FUNCTION rr.clear_grants() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      DELETE FROM rr.document_permissions WHERE workspace_id=NEW.workspace_id AND user_id=NEW.user_id;
      RETURN NEW;
    END $$;
    CREATE TRIGGER clear_grants AFTER UPDATE ON rr.workspace_members FOR EACH ROW
      WHEN (NEW.status='revoked') EXECUTE FUNCTION rr.clear_grants();

    CREATE FUNCTION rr.guard_doc() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      IF NEW.visibility IS DISTINCT FROM OLD.visibility OR NEW.status IS DISTINCT FROM OLD.status THEN
        IF OLD.created_by IS DISTINCT FROM rr.actor() THEN
          RAISE insufficient_privilege;
        END IF;
        DELETE FROM rr.document_permissions WHERE workspace_id=OLD.workspace_id AND document_id=OLD.id;
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER guard_doc BEFORE UPDATE ON rr.documents FOR EACH ROW EXECUTE FUNCTION rr.guard_doc();

    -- Deleted rows cannot satisfy SELECT policies on UPDATE RETURNING.
    CREATE FUNCTION rr.delete_doc(d uuid) RETURNS boolean
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      UPDATE rr.documents SET status='deleted',deleted_at=now()
      WHERE id=d AND workspace_id=rr.scope() AND created_by=rr.actor() AND deleted_at IS NULL
        AND rr.member_role(workspace_id) IN ('owner','admin','editor');
      RETURN FOUND;
    END $$;
    CREATE FUNCTION rr.delete_workspace(w uuid) RETURNS boolean
    LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    BEGIN
      UPDATE rr.workspaces SET deleted_at=now()
      WHERE id=w AND w=rr.scope() AND rr.member_role(w)='owner' AND deleted_at IS NULL;
      RETURN FOUND;
    END $$;
    REVOKE ALL ON ALL FUNCTIONS IN SCHEMA rr FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION rr.delete_doc(uuid),rr.delete_workspace(uuid),rr.actor(),rr.scope(),rr.member_role(uuid),rr.owns_doc(uuid) TO researchrag;
    GRANT USAGE ON SCHEMA rr TO researchrag;
    """)
    for table in tables:
        op.execute(f"ALTER TABLE rr.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"GRANT SELECT ON rr.{table} TO researchrag")
    op.execute("""
    GRANT UPDATE(display_name) ON rr.users TO researchrag;
    CREATE POLICY profile ON rr.users USING (id=rr.actor());

    GRANT INSERT(id,name,slug,created_by),UPDATE(name,slug) ON rr.workspaces TO researchrag;
    CREATE POLICY list ON rr.workspaces FOR SELECT USING (rr.member_role(id) IS NOT NULL);
    CREATE POLICY create_workspace ON rr.workspaces FOR INSERT WITH CHECK (created_by=rr.actor() AND id=rr.scope());
    CREATE POLICY manage ON rr.workspaces FOR UPDATE USING (rr.member_role(id)='owner');

    GRANT INSERT(workspace_id,user_id,role),UPDATE(role,status) ON rr.workspace_members TO researchrag;
    CREATE POLICY members ON rr.workspace_members FOR SELECT USING (rr.member_role(workspace_id) IS NOT NULL);
    CREATE POLICY manage ON rr.workspace_members FOR ALL USING (
      (rr.member_role(workspace_id)='owner' AND role<>'owner') OR
      (rr.member_role(workspace_id)='admin' AND role IN ('editor','viewer')));

    GRANT INSERT(workspace_id,name,description,created_by),UPDATE(name,description),DELETE ON rr.collections TO researchrag;
    CREATE POLICY list ON rr.collections FOR SELECT USING (rr.member_role(workspace_id) IS NOT NULL);
    CREATE POLICY create_collection ON rr.collections FOR INSERT WITH CHECK
      (created_by=rr.actor() AND rr.member_role(workspace_id) IN ('owner','admin','editor'));
    CREATE POLICY edit ON rr.collections FOR UPDATE USING (rr.member_role(workspace_id) IN ('owner','admin','editor'));
    CREATE POLICY remove ON rr.collections FOR DELETE USING (rr.member_role(workspace_id) IN ('owner','admin','editor'));

    GRANT INSERT(workspace_id,title,visibility,created_by), UPDATE(title,visibility) ON rr.documents TO researchrag;
    CREATE POLICY list ON rr.documents FOR SELECT USING (
      deleted_at IS NULL AND rr.member_role(workspace_id) IS NOT NULL AND
      (created_by=rr.actor() OR visibility='workspace' OR
        (visibility='restricted' AND EXISTS (SELECT FROM rr.document_permissions p
          WHERE p.document_id=documents.id AND p.user_id=rr.actor()))));
    CREATE POLICY create_doc ON rr.documents FOR INSERT WITH CHECK
      (created_by=rr.actor() AND rr.member_role(workspace_id) IN ('owner','admin','editor'));
    CREATE POLICY edit ON rr.documents FOR UPDATE USING (
      deleted_at IS NULL AND created_by=rr.actor() AND rr.member_role(workspace_id) IN ('owner','admin','editor'))
      WITH CHECK (created_by=rr.actor() AND rr.member_role(workspace_id) IN ('owner','admin','editor'));

    CREATE POLICY delegated_edit ON rr.documents FOR UPDATE USING (
      deleted_at IS NULL AND visibility='restricted' AND rr.member_role(workspace_id) IN ('owner','admin','editor')
      AND EXISTS (SELECT FROM rr.document_permissions p WHERE p.document_id=documents.id
        AND p.user_id=rr.actor() AND p.permission='edit'));

    GRANT INSERT,DELETE ON rr.collection_documents TO researchrag;
    CREATE POLICY links ON rr.collection_documents FOR SELECT USING
      (workspace_id=rr.scope() AND EXISTS (SELECT FROM rr.documents WHERE id=document_id));
    CREATE POLICY manage ON rr.collection_documents FOR ALL USING
      (workspace_id=rr.scope() AND rr.owns_doc(document_id) AND rr.member_role(workspace_id) IN ('owner','admin','editor'));

    GRANT INSERT,UPDATE(permission),DELETE ON rr.document_permissions TO researchrag;
    CREATE POLICY see_grant ON rr.document_permissions FOR SELECT USING (
      rr.member_role(workspace_id) IS NOT NULL AND user_id=rr.actor());
    CREATE POLICY manage ON rr.document_permissions FOR ALL USING (
      rr.member_role(workspace_id) IN ('owner','admin','editor') AND rr.owns_doc(document_id))
      WITH CHECK (rr.member_role(workspace_id) IN ('owner','admin','editor') AND rr.owns_doc(document_id)
        AND EXISTS (SELECT FROM rr.workspace_members m WHERE m.workspace_id=document_permissions.workspace_id
          AND m.user_id=document_permissions.user_id AND m.status='active'));

    GRANT INSERT(workspace_id,actor_id,action,resource_type,resource_id) ON rr.audit_logs TO researchrag;
    CREATE POLICY append ON rr.audit_logs FOR INSERT WITH CHECK
      (actor_id=rr.actor() AND rr.member_role(workspace_id) IS NOT NULL);
    CREATE POLICY history ON rr.audit_logs FOR SELECT USING (rr.member_role(workspace_id) IN ('owner','admin'));
    """)


def downgrade() -> None:
    op.execute("REVOKE USAGE ON SCHEMA rr FROM researchrag")
    for table in tables:
        for policy in (
            "delegated_edit",
            "profile",
            "list",
            "create_workspace",
            "manage",
            "members",
            "create_collection",
            "edit",
            "remove",
            "create_doc",
            "links",
            "see_grant",
            "append",
            "history",
        ):
            op.execute(f"DROP POLICY IF EXISTS {policy} ON rr.{table}")
        op.execute(f"REVOKE ALL ON rr.{table} FROM researchrag")
        op.execute(f"ALTER TABLE rr.{table} DISABLE ROW LEVEL SECURITY")
    op.execute("""
    DROP TRIGGER guard_doc ON rr.documents;
    DROP FUNCTION rr.guard_doc(),rr.delete_doc(uuid),rr.delete_workspace(uuid);
    DROP TRIGGER clear_grants ON rr.workspace_members;
    DROP TRIGGER add_owner ON rr.workspaces;
    DROP FUNCTION rr.clear_grants(),rr.add_owner(),rr.owns_doc(uuid),rr.member_role(uuid),rr.scope(),rr.actor();
    """)
