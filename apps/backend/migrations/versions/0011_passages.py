"""Append-only, permission-scoped source passages."""

from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE rr.passages (
        workspace_id uuid NOT NULL,
        document_id uuid NOT NULL,
        revision integer NOT NULL CHECK (revision > 0),
        position integer NOT NULL CHECK (position >= 0),
        content text NOT NULL CHECK (length(content) BETWEEN 1 AND 1200),
        model text NOT NULL,
        embedding vector(384) NOT NULL,
        PRIMARY KEY(workspace_id,document_id,revision,position),
        FOREIGN KEY(workspace_id,document_id) REFERENCES rr.documents(workspace_id,id)
    );
    CREATE INDEX passage_terms ON rr.passages USING gin(to_tsvector('english',content));
    ALTER TABLE rr.passages ENABLE ROW LEVEL SECURITY;
    GRANT SELECT, INSERT ON rr.passages TO researchrag;
    CREATE POLICY visible ON rr.passages FOR SELECT USING (
        workspace_id=rr.scope() AND EXISTS (
          SELECT FROM rr.documents d WHERE d.id=passages.document_id
          AND d.workspace_id=passages.workspace_id AND d.deleted_at IS NULL));
    CREATE POLICY publish ON rr.passages FOR INSERT WITH CHECK (
        workspace_id=rr.scope() AND rr.member_role(workspace_id) IN ('owner','admin','editor')
        AND EXISTS (SELECT FROM rr.documents d WHERE d.id=passages.document_id
          AND d.workspace_id=passages.workspace_id AND d.deleted_at IS NULL
          AND (d.created_by=rr.actor() OR (d.visibility='restricted' AND EXISTS (
            SELECT FROM rr.document_permissions p WHERE p.document_id=d.id
            AND p.workspace_id=d.workspace_id AND p.user_id=rr.actor() AND p.permission='edit')))));
    """)


def downgrade() -> None:
    op.execute("DROP TABLE rr.passages")
