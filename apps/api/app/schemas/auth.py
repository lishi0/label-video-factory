from __future__ import annotations

from uuid import UUID

from pydantic import EmailStr, Field

from app.models import UserRole
from app.schemas.common import APIModel


class RegisterRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=128)
    organization_name: str = Field(min_length=1, max_length=128)


class LoginRequest(APIModel):
    email: EmailStr
    password: str


class TokenResponse(APIModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(APIModel):
    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool


class MembershipResponse(APIModel):
    organization_id: UUID
    organization_name: str
    role: UserRole


class MeResponse(APIModel):
    user: UserResponse
    memberships: list[MembershipResponse]
