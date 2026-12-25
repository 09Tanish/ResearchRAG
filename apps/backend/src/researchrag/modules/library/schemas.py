from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Visibility = Literal["workspace", "private", "restricted"]
Access = Literal["read", "edit"]
Title = Annotated[str, Field(min_length=1, max_length=250)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CollectionInput(Input):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)


class CreateDocument(Input):
    title: Title
    visibility: Visibility = "private"


class EditDocument(Input):
    title: Title | None = None
    visibility: Visibility | None = None

    @model_validator(mode="after")
    def valid_patch(self) -> "EditDocument":
        if (
            not self.model_fields_set
            or None in self.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("Supply title or visibility")
        return self


class Grant(Input):
    permission: Access


class Permission(Grant):
    user_id: UUID


class Resource(BaseModel):
    id: UUID
    created_by: UUID
    created_at: datetime


class Collection(Resource):
    name: str
    description: str | None


class Document(Resource):
    title: str
    visibility: Visibility
    status: str
    can_manage: bool
    can_edit: bool
    collection_ids: list[UUID]


class Page[T](BaseModel):
    items: list[T]
    next_cursor: UUID | None


class Recent(BaseModel):
    id: UUID
    title: str
    visibility: Visibility
    created_at: datetime


class Overview(BaseModel):
    documents: int
    collections: int
    members: int
    recent: list[Recent]
