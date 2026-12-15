from datetime import datetime

from pydantic import EmailStr, Field, field_validator

from app.models.enums import PlatformRole
from app.schemas.common import APIModel


class UserPublic(APIModel):
    id: str
    email: EmailStr
    full_name: str
    platform_role: PlatformRole
    is_active: bool
    email_verified: bool
    avatar_url: str | None
    created_at: datetime


class UserUpdate(APIModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    avatar_url: str | None = Field(default=None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar_url(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("Avatar URL must start with http:// or https://")
        return value
