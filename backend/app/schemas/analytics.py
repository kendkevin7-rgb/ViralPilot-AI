from datetime import date, datetime
from typing import Literal

from app.models.enums import AdPlatform, MetricKind
from app.schemas.common import APIModel


class MetricAvailability(APIModel):
    metric: MetricKind
    available: bool


class AnalyticsTotals(APIModel):
    followers: int | None = None
    audience_gained: int | None = None
    reach: int | None = None
    impressions: int | None = None
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    clicks: int | None = None
    conversions: int | None = None
    engagements: int | None = None


class DailyPoint(APIModel):
    date: date
    values: dict[str, int | None]


class PlatformBreakdown(APIModel):
    platform: AdPlatform
    post_count: int
    totals: AnalyticsTotals
    engagement_rate: float | None


class AnalyticsOverview(APIModel):
    organization_id: str
    days: int
    provider_mode: str
    provider_name: str
    is_mock: bool
    data_note: str
    has_data: bool
    generated_at: datetime
    totals: AnalyticsTotals
    previous_totals: AnalyticsTotals
    deltas: dict[str, float | None]
    daily: list[DailyPoint]
    platforms: list[PlatformBreakdown]
    metric_availability: list[MetricAvailability]
    last_ingested_at: datetime | None
    published_posts: int
    connected_accounts: int


class PostPerformance(APIModel):
    job_id: str
    platform: AdPlatform
    headline: str
    account_name: str
    published_at: datetime | None
    engagements: int | None
    reach: int | None
    impressions: int | None
    engagement_rate: float | None
    metrics_available: list[MetricKind]
    is_mock: bool


class PostPerformanceList(APIModel):
    order: Literal["top", "bottom"]
    items: list[PostPerformance]
    data_note: str


class BestTimeSlot(APIModel):
    platform: AdPlatform
    day_of_week: int
    hour: int
    score: float
    sample_size: int
    basis: Literal["historical_performance", "audience_activity", "rule_of_thumb"]
    confidence: float


class BestTimesResponse(APIModel):
    timezone: str
    data_sufficient: bool
    disclaimer: str
    provider_mode: str
    is_mock: bool
    slots: list[BestTimeSlot]


class AudienceSlotPublic(APIModel):
    platform: AdPlatform
    day_of_week: int
    hour: int
    score: float
    sample_size: int
    is_mock: bool


class PeakWindow(APIModel):
    platform: AdPlatform
    day_of_week: int
    hour: int
    score: float


class AudienceActivityResponse(APIModel):
    slots: list[AudienceSlotPublic]
    peaks: list[PeakWindow]
    data_note: str


class AnalyticsIngestResult(APIModel):
    accounts_processed: int
    posts_processed: int
    snapshots_upserted: int
    metrics_upserted: int
    audience_slots_upserted: int
    provider_mode: str
    provider_name: str
    is_mock: bool
    data_note: str
    ingested_at: datetime
