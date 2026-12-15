from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.models.enums import AdAssetKind, AdObjective, AdPlatform, AdStatus
from app.schemas.common import APIModel

AdTone = Literal[
    "professional",
    "conversational",
    "promotional",
    "educational",
    "entertaining",
    "storytelling",
]

AD_TONES: tuple[str, ...] = (
    "professional",
    "conversational",
    "promotional",
    "educational",
    "entertaining",
    "storytelling",
)


class AdProjectCreate(APIModel):
    product_name: str = Field(min_length=2, max_length=200)
    product_description: str = Field(min_length=10, max_length=4000)
    price: str | None = Field(default=None, max_length=50)
    promotion: str | None = Field(default=None, max_length=300)
    target_audience: str = Field(min_length=2, max_length=300)
    objective: AdObjective
    tone: AdTone

    @field_validator("product_name", "target_audience")
    @classmethod
    def clean_required(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("product_description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Describe the product in at least 10 characters.")
        return cleaned

    @field_validator("price", "promotion")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdProjectUpdate(APIModel):
    product_name: str | None = Field(default=None, min_length=2, max_length=200)
    product_description: str | None = Field(default=None, min_length=10, max_length=4000)
    price: str | None = Field(default=None, max_length=50)
    promotion: str | None = Field(default=None, max_length=300)
    target_audience: str | None = Field(default=None, min_length=2, max_length=300)
    objective: AdObjective | None = None
    tone: AdTone | None = None

    @field_validator("product_name", "product_description", "target_audience")
    @classmethod
    def clean_required(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("price", "promotion")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class PlatformFormatPublic(APIModel):
    label: str
    max_headline: int
    max_caption: int
    max_description: int
    max_cta: int
    max_hashtags: int
    supports_script: bool
    style: str


class AdVariantPublic(APIModel):
    id: str
    platform: AdPlatform
    headline: str
    caption: str
    description: str
    cta: str
    hashtags: list[str]
    script: str | None
    provider: str
    model: str | None
    generation: int
    is_edited: bool
    is_approved: bool
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    format: PlatformFormatPublic


class AdAssetPublic(APIModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    kind: AdAssetKind
    created_at: datetime


class AIUsagePublic(APIModel):
    used: int
    limit: int
    remaining: int
    period_start: datetime
    resets_at: datetime
    provider: str
    provider_model: str
    provider_is_mock: bool


class AIProviderPublic(APIModel):
    name: str
    model: str
    is_mock: bool
    configured: bool


class GenerateAdRequest(APIModel):
    platforms: list[AdPlatform] = Field(min_length=1, max_length=len(AdPlatform))

    @field_validator("platforms")
    @classmethod
    def unique_platforms(cls, values: list[AdPlatform]) -> list[AdPlatform]:
        deduped: list[AdPlatform] = []
        for value in values:
            if value not in deduped:
                deduped.append(value)
        return deduped


class AdVariantUpdate(APIModel):
    headline: str | None = Field(default=None, max_length=300)
    caption: str | None = Field(default=None, max_length=5000)
    description: str | None = Field(default=None, max_length=5000)
    cta: str | None = Field(default=None, max_length=200)
    hashtags: list[str] | None = Field(default=None, max_length=30)
    script: str | None = Field(default=None, max_length=5000)

    @field_validator("hashtags")
    @classmethod
    def clean_hashtags(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        cleaned: list[str] = []
        for value in values:
            tag = value.strip()
            if not tag:
                continue
            if not tag.startswith("#"):
                tag = f"#{tag}"
            if len(tag) > 60:
                raise ValueError("Hashtags must be 60 characters or fewer.")
            if tag not in cleaned:
                cleaned.append(tag)
        return cleaned

    @model_validator(mode="after")
    def at_least_one_field(self) -> "AdVariantUpdate":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class AdProjectSummary(APIModel):
    id: str
    product_name: str
    status: AdStatus
    objective: AdObjective
    tone: str
    target_audience: str
    variant_count: int
    asset_count: int
    platforms: list[AdPlatform]
    created_at: datetime
    updated_at: datetime


class AdProjectDetail(AdProjectSummary):
    product_description: str
    price: str | None
    promotion: str | None
    variants: list[AdVariantPublic]
    assets: list[AdAssetPublic]
    usage: AIUsagePublic
