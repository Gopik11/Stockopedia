import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.auth.security import check_password_strength


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    # Both optional with safe defaults so the pre-existing `/auth/register`
    # contract (email+password only) keeps working unchanged for every caller
    # that predates organizations — including the test suite's
    # `make_authenticated_client` fixture. "internal" is intentionally not a
    # valid literal here: it's a superadmin-provisioned-only plan. "enterprise"
    # is accepted at this schema layer (so the API recognizes it as a real
    # plan) but rejected in app.auth.service.register_user with a clear
    # message — self-serve register is Mini-only by product decision;
    # Enterprise is operator-provisioned via POST /platform/orgs.
    org_name: str | None = Field(default=None, max_length=200)
    plan_code: Literal["mini", "enterprise"] = "mini"

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        return check_password_strength(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    org_id: uuid.UUID | None = None


class SwitchOrgRequest(BaseModel):
    org_id: uuid.UUID


class RefreshRequest(BaseModel):
    refresh_token: str


class OrgRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str


class EntitlementsRead(BaseModel):
    edition: str
    access: bool
    grace: bool
    features: dict[str, bool]
    plan_code: str | None
    status: str | None
    role: str | None
    seats_used: int
    seat_limit: int | None
    accounts_used: int
    account_limit: int | None
    entitlements_ver: int


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    org: OrgRead | None = None
    entitlements: EntitlementsRead | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    created_at: datetime


class MeResponse(UserRead):
    org: OrgRead | None = None
    entitlements: EntitlementsRead | None = None
    is_platform_admin: bool = False
    platform_role: str | None = None


class RegisterResponse(BaseModel):
    user: UserRead
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    org: OrgRead | None = None
    entitlements: EntitlementsRead | None = None


# --- One-time password links (staff setup, password reset) and change-password.
# Tokens travel in request bodies, never URLs, so they can't land in access logs.


class PasswordTokenInspectRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class PasswordTokenInfo(BaseModel):
    email: str
    purpose: Literal["setup", "reset"]
    expires_at: datetime


class PasswordTokenCompleteRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        return check_password_strength(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)
    # This device's refresh token: kept signed in, every other session ends.
    refresh_token: str | None = None

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        return check_password_strength(value)
