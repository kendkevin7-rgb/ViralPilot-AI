from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import APIModel

BRAND_TONES = (
    "professional",
    "conversational",
    "promotional",
    "educational",
    "entertaining",
    "storytelling",
)

BrandTone = Literal[
    "professional",
    "conversational",
    "promotional",
    "educational",
    "entertaining",
    "storytelling",
]


class BusinessProfileBase(APIModel):
    name: str = Field(min_length=2, max_length=200)
    industry: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=4000)
    country: str = Field(default="RW", min_length=2, max_length=2)
    city: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=500)
    target_audience: str | None = Field(default=None, max_length=2000)
    brand_tone: BrandTone | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    is_primary: bool = False

    @field_validator("name", "industry")
    @classmethod
    def clean_required(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str) -> str:
        return value.upper()

    @field_validator("website", "logo_url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return value


class BusinessProfileCreate(BusinessProfileBase):
    pass


class BusinessProfileUpdate(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    city: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=500)
    target_audience: str | None = Field(default=None, max_length=2000)
    brand_tone: BrandTone | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    is_primary: bool | None = None

    @field_validator("name", "industry")
    @classmethod
    def clean_names(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @field_validator("website", "logo_url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return value


class BusinessProfilePublic(BusinessProfileBase):
    id: str
    organization_id: str
    created_at: datetime
    updated_at: datetime
