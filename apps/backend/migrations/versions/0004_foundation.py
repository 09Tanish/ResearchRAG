from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("""CREATE TABLE rr.document_permissions (
	user_id UUID NOT NULL, 
	permission VARCHAR NOT NULL, 
	workspace_id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	PRIMARY KEY (user_id, workspace_id, document_id), 
	FOREIGN KEY(workspace_id, document_id) REFERENCES rr.documents (workspace_id, id), 
	FOREIGN KEY(workspace_id, user_id) REFERENCES rr.workspace_members (workspace_id, user_id), 
	CHECK (permission in ('read','edit'))
)""")
    op.execute("""CREATE TABLE rr.audit_logs (
	workspace_id UUID NOT NULL, 
	actor_id UUID NOT NULL, 
	action VARCHAR NOT NULL, 
	resource_type VARCHAR NOT NULL, 
	resource_id UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(workspace_id, actor_id) REFERENCES rr.workspace_members (workspace_id, user_id)
)""")


def downgrade() -> None:
    op.drop_table("audit_logs", schema="rr")
    op.drop_table("document_permissions", schema="rr")
