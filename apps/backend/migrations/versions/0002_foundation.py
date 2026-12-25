from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""CREATE TABLE rr.users (
	auth_subject UUID NOT NULL, 
	display_name VARCHAR NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (auth_subject)
)""")
    op.execute("""CREATE TABLE rr.workspaces (
	name VARCHAR NOT NULL, 
	slug VARCHAR NOT NULL, 
	created_by UUID NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug), 
	FOREIGN KEY(created_by) REFERENCES rr.users (id)
)""")
    op.execute("""CREATE TABLE rr.workspace_members (
	workspace_id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	role VARCHAR NOT NULL, 
	status VARCHAR DEFAULT 'active' NOT NULL, 
	joined_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (workspace_id, user_id), 
	CHECK (role in ('owner','admin','editor','viewer')), 
	CHECK (status in ('active','revoked')), 
	FOREIGN KEY(workspace_id) REFERENCES rr.workspaces (id), 
	FOREIGN KEY(user_id) REFERENCES rr.users (id)
)""")


def downgrade() -> None:
    op.drop_table("workspace_members", schema="rr")
    op.drop_table("workspaces", schema="rr")
    op.drop_table("users", schema="rr")
