"""Request/response schemas for accounts and sessions."""

from datetime import datetime

from pydantic import BaseModel, Field

from ..models.user import UserRole, UserStatus


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=256)
    name: str = Field(default="", max_length=120)
    registration_token: str = Field(default="", max_length=32)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ForgotPasswordResponse(BaseModel):
    status: str
    reset_token: str | None = None


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    token: str = Field(min_length=10, max_length=32)
    new_password: str = Field(min_length=8, max_length=256)


class UserCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=256)
    name: str = Field(default="", max_length=120)
    nickname: str = Field(default="", max_length=120)
    role: UserRole = UserRole.MEMBER
    group: str = Field(default="", max_length=120)


class UserUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    nickname: str | None = Field(default=None, max_length=120)
    role: UserRole | None = None
    status: UserStatus | None = None
    password: str | None = Field(default=None, min_length=8, max_length=256)
    group: str | None = Field(default=None, max_length=120)
    managed_user_ids: list[str] | None = None
    managed_groups: list[str] | None = None
    registration_token_quota: int | None = Field(default=None, ge=0, le=10000)


class TokenIssueRequest(BaseModel):
    expires_at: datetime | None = None


class NicknameUpdateRequest(BaseModel):
    nickname: str = Field(default="", max_length=120)


class PreferencesUpdateRequest(BaseModel):
    preferences: dict = Field(default_factory=dict)


class PreferencesImportRequest(BaseModel):
    backup: dict
