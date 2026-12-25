from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    MetaData,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(schema="rr")


class Record:
    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Record, Base):
    __tablename__ = "users"
    auth_subject: Mapped[UUID] = mapped_column(unique=True)
    display_name: Mapped[str]


class Workspace(Record, Base):
    __tablename__ = "workspaces"
    name: Mapped[str]
    slug: Mapped[str] = mapped_column(unique=True)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("rr.users.id"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Member(Base):
    __tablename__ = "workspace_members"
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("rr.workspaces.id"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("rr.users.id"), primary_key=True)
    role: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="active")
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        CheckConstraint("role in ('owner','admin','editor','viewer')"),
        CheckConstraint("status in ('active','revoked')"),
    )


class Resource(Record):
    workspace_id: Mapped[UUID]
    created_by: Mapped[UUID]


def resource_constraints() -> tuple[UniqueConstraint, ForeignKeyConstraint]:
    return UniqueConstraint("workspace_id", "id"), ForeignKeyConstraint(
        ["workspace_id", "created_by"],
        ["rr.workspace_members.workspace_id", "rr.workspace_members.user_id"],
    )


class Collection(Resource, Base):
    __tablename__ = "collections"
    name: Mapped[str]
    description: Mapped[str | None]
    __table_args__ = resource_constraints()


class Document(Resource, Base):
    __tablename__ = "documents"
    title: Mapped[str]
    visibility: Mapped[str] = mapped_column(server_default="private")
    status: Mapped[str] = mapped_column(server_default="draft")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        *resource_constraints(),
        CheckConstraint("visibility in ('private','restricted','workspace')"),
        CheckConstraint("status in ('draft','deleted')"),
        CheckConstraint("(status='deleted')=(deleted_at IS NOT NULL)"),
    )


class DocumentLink:
    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    document_id: Mapped[UUID] = mapped_column(primary_key=True)


def document_fk() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["workspace_id", "document_id"],
        ["rr.documents.workspace_id", "rr.documents.id"],
    )


class CollectionDocument(DocumentLink, Base):
    __tablename__ = "collection_documents"
    collection_id: Mapped[UUID] = mapped_column(primary_key=True)
    __table_args__ = (
        document_fk(),
        ForeignKeyConstraint(
            ["workspace_id", "collection_id"],
            ["rr.collections.workspace_id", "rr.collections.id"],
            ondelete="CASCADE",
        ),
    )


class DocumentPermission(DocumentLink, Base):
    __tablename__ = "document_permissions"
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    permission: Mapped[str]
    __table_args__ = (
        document_fk(),
        ForeignKeyConstraint(
            ["workspace_id", "user_id"],
            ["rr.workspace_members.workspace_id", "rr.workspace_members.user_id"],
        ),
        CheckConstraint("permission in ('read','edit')"),
    )


class AuditLog(Record, Base):
    __tablename__ = "audit_logs"
    workspace_id: Mapped[UUID]
    actor_id: Mapped[UUID]
    recipient_id: Mapped[UUID | None]
    action: Mapped[str]
    resource_type: Mapped[str]
    resource_id: Mapped[UUID]
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "recipient_id"],
            ["rr.workspace_members.workspace_id", "rr.workspace_members.user_id"],
            name="audit_recipient_member",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "actor_id"],
            ["rr.workspace_members.workspace_id", "rr.workspace_members.user_id"],
        ),
    )
