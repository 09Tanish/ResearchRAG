from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Assignable = Literal["admin", "editor", "viewer"]
Role = Literal["owner"] | Assignable


class Name(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)


class Workspace(Name):
    id: UUID
    slug: str
    role: Role


class ChangeRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Assignable


class AddMember(ChangeRole):
    user_id: UUID


class Member(BaseModel):
    user_id: UUID
    display_name: str
    role: Role
