"""Auth request and response bodies. Registration cannot choose a role."""
from typing import Literal

from pydantic import BaseModel, EmailStr, field_validator

AccountEmail = Literal["admin@virasat.local", "researcher@virasat.local", "contributor@virasat.local"] | EmailStr


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: str | None = None

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class LoginRequest(BaseModel):
    email: AccountEmail
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
