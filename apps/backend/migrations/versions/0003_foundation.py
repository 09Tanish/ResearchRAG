from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""CREATE TABLE rr.collections (
	name VARCHAR NOT NULL, 
	description VARCHAR, 
	workspace_id UUID NOT NULL, 
	created_by UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (workspace_id, id), 
	FOREIGN KEY(workspace_id, created_by) REFERENCES rr.workspace_members (workspace_id, user_id)
)""")
    op.execute("""CREATE TABLE rr.documents (
	title VARCHAR NOT NULL, 
	visibility VARCHAR DEFAULT 'private' NOT NULL, 
	status VARCHAR DEFAULT 'draft' NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	workspace_id UUID NOT NULL, 
	created_by UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (workspace_id, id), 
	FOREIGN KEY(workspace_id, created_by) REFERENCES rr.workspace_members (workspace_id, user_id), 
	CHECK (visibility in ('private','restricted','workspace')), 
	CHECK (status in ('draft','deleted')), 
	CHECK ((status='deleted')=(deleted_at IS NOT NULL))
)""")
    op.execute("""CREATE TABLE rr.collection_documents (
	collection_id UUID NOT NULL, 
	workspace_id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	PRIMARY KEY (collection_id, workspace_id, document_id), 
	FOREIGN KEY(workspace_id, document_id) REFERENCES rr.documents (workspace_id, id), 
	FOREIGN KEY(workspace_id, collection_id) REFERENCES rr.collections (workspace_id, id) ON DELETE CASCADE
)""")


def downgrade() -> None:
    op.drop_table("collection_documents", schema="rr")
    op.drop_table("documents", schema="rr")
    op.drop_table("collections", schema="rr")
