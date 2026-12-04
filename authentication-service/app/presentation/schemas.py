"""Strict Pydantic v2 HTTP contracts."""
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterRequest(StrictModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(min_length=12, max_length=128)


class LoginRequest(StrictModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=40, max_length=512)


class ValidateTokenRequest(StrictModel):
    token: str = Field(min_length=1, max_length=4096)


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
    new_password_confirmation: str = Field(min_length=12, max_length=128)


class ResetRequest(StrictModel):
    email: str = Field(max_length=254)


class ResetConfirm(StrictModel):
    reset_token: str = Field(min_length=40, max_length=512)
    new_password: str = Field(min_length=12, max_length=128)
    new_password_confirmation: str = Field(min_length=12, max_length=128)


class StatusRequest(StrictModel):
    status: Literal["PENDING", "ACTIVE", "BLOCKED", "DISABLED"]
    reason: str = Field(min_length=3, max_length=200)


class RoleRequest(StrictModel):
    role_name: Literal["USER", "ADMIN"]
