import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr

from app.auth.schemas import EntitlementsRead

Role = Literal["owner", "admin", "pm", "viewer"]


class OrgOverview(BaseModel):
    id: uuid.UUID
    name: str
    display_name: str | None
    slug: str
    kind: str
    status: str
    role: str | None
    entitlements: EntitlementsRead


class MemberRead(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str


class MembersResponse(BaseModel):
    members: list[MemberRead]
    seat_limit: int | None
    seats_used: int


class InviteRequest(BaseModel):
    email: EmailStr
    role: Role = "viewer"


class InviteResponse(BaseModel):
    added: bool
    member: MemberRead


class UpdateMemberRequest(BaseModel):
    role: Role
