"""Authentication request/response schemas."""

import re
import uuid

from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        # Allows special-use local demo domains (e.g. admin@civicsense.local)
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned


class UserProfile(BaseModel):
    id: uuid.UUID
    email: str | None
    role: str
    display_name: str

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    user: UserProfile
    access_token: str
    token_type: str = "bearer"
