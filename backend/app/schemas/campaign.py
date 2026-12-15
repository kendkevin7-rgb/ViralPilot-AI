from datetime import date, datetime

from pydantic import Field, field_validator

from app.models.enums import AdPlatform, CampaignObjective, CampaignStatus, PublishingStatus
from app.schemas.analytics import AnalyticsTotals, PlatformBreakdown
from app.schemas.common import APIModel


class CampaignCreate(APIModel):
    name: str = Field(min_length=2, max_length=200)
    objective: CampaignObjective
    status: CampaignStatus = CampaignStatus.DRAFT
    start_date: date
    end_date: date
    target_audience: str = Field(min_length=2, max_length=300)
    product_summary: str | None = Field(default=None, max_length=2000)
    budget_cents: int | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, value: date, info):
        start = info.data.get("start_date")
        if start and value < start:
            raise ValueError("end_date must be on or after start_date.")
        return value


class CampaignUpdate(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    objective: CampaignObjective | None = None
    status: CampaignStatus | None = None
    start_date: date | None = None
    end_date: date | None = None
    target_audience: str | None = Field(default=None, min_length=2, max_length=300)
    product_summary: str | None = Field(default=None, max_length=2000)
    budget_cents: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class CampaignPostAttach(APIModel):
    publishing_job_id: str


class CampaignPostRef(APIModel):
    job_id: str
    platform: AdPlatform
    status: PublishingStatus
    headline: str
    scheduled_for: datetime
    published_at: datetime | None


class CampaignPublic(APIModel):
    id: str
    name: str
    objective: CampaignObjective
    status: CampaignStatus
    start_date: date
    end_date: date
    target_audience: str
    product_summary: str | None
    budget_cents: int | None
    currency: str
    notes: str | None
    post_count: int
    created_at: datetime
    updated_at: datetime


class CampaignResults(APIModel):
    totals: AnalyticsTotals
    engagement_rate: float | None
    posts_count: int
    published_count: int
    scheduled_count: int
    failed_count: int
    platforms: list[PlatformBreakdown]
    data_note: str


class CampaignDetail(CampaignPublic):
    posts: list[CampaignPostRef]
    results: CampaignResults
    paid_disclaimer: str
