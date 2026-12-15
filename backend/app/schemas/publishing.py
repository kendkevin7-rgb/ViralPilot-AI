from datetime import datetime

from pydantic import Field, field_validator

from app.models.enums import AdPlatform, PublishingAttemptStatus, PublishingStatus
from app.schemas.common import APIModel
from app.schemas.social import SocialAccountPublic


class PublishingJobCreate(APIModel):
    variant_id: str
    social_account_ids: list[str] = Field(min_length=1, max_length=10)
    scheduled_for: datetime
    timezone: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("social_account_ids")
    @classmethod
    def unique_accounts(cls, values: list[str]) -> list[str]:
        deduped: list[str] = []
        for value in values:
            if value not in deduped:
                deduped.append(value)
        return deduped

    @field_validator("scheduled_for")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("scheduled_for must include a timezone offset.")
        return value


class PublishingBulkCreate(APIModel):
    variant_id: str
    social_account_ids: list[str] = Field(min_length=1, max_length=10)
    scheduled_times: list[datetime] = Field(min_length=1, max_length=20)
    timezone: str | None = Field(default=None, max_length=80)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("social_account_ids")
    @classmethod
    def unique_accounts(cls, values: list[str]) -> list[str]:
        deduped: list[str] = []
        for value in values:
            if value not in deduped:
                deduped.append(value)
        return deduped

    @field_validator("scheduled_times")
    @classmethod
    def unique_aware_times(cls, values: list[datetime]) -> list[datetime]:
        deduped: list[datetime] = []
        for value in values:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("Every scheduled time must include a timezone offset.")
            if value not in deduped:
                deduped.append(value)
        return deduped


class PublishingAttemptPublic(APIModel):
    id: str
    attempt_number: int
    status: PublishingAttemptStatus
    error: str | None
    http_status: int | None
    started_at: datetime
    finished_at: datetime | None


class PublishingAccountRef(APIModel):
    id: str
    account_name: str
    platform: AdPlatform
    is_mock: bool


class PublishingJobPublic(APIModel):
    id: str
    platform: AdPlatform
    status: PublishingStatus
    scheduled_for: datetime
    timezone: str
    account: PublishingAccountRef
    ad_project_id: str | None
    ad_variant_id: str | None
    headline: str
    caption: str
    description: str
    cta: str
    hashtags: list[str]
    script: str | None
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None
    external_post_id: str | None
    last_error: str | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PublishingJobDetail(PublishingJobPublic):
    attempts: list[PublishingAttemptPublic]


class PublishingVariantOption(APIModel):
    variant_id: str
    project_id: str
    product_name: str
    platform: AdPlatform
    headline: str
    caption: str


class PublishingOptions(APIModel):
    variants: list[PublishingVariantOption]
    accounts: list[SocialAccountPublic]
    timezone: str
    provider_mode: str


__all__ = [
    "PublishingAccountRef",
    "PublishingAttemptPublic",
    "PublishingBulkCreate",
    "PublishingJobCreate",
    "PublishingJobDetail",
    "PublishingJobPublic",
    "PublishingOptions",
    "PublishingVariantOption",
]
