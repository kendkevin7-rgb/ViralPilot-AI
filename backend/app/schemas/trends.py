from datetime import datetime

from pydantic import Field

from app.models.enums import AdPlatform, TrendCategory, TrendDirection
from app.schemas.common import APIModel


class TrendObservationPublic(APIModel):
    observed_at: datetime
    score: float
    growth_rate: float
    engagement_signal: float
    search_interest: float | None
    data_points: int


class TrendPublic(APIModel):
    id: str
    platform: AdPlatform
    category: TrendCategory
    name: str
    country: str
    region: str | None
    direction: TrendDirection
    score: float
    growth_rate: float
    engagement_signal: float
    search_interest: float | None
    consistency: float
    relevance: float
    confidence: float
    data_points: int
    age_days: int
    source: str
    is_mock: bool
    first_seen_at: datetime
    last_seen_at: datetime


class TrendDetail(TrendPublic):
    observations: list[TrendObservationPublic]


class TrendOverview(APIModel):
    items: list[TrendPublic]
    total: int
    provider_mode: str
    last_refreshed_at: datetime | None
    data_note: str


class TrendRefreshRequest(APIModel):
    platforms: list[AdPlatform] | None = Field(default=None, max_length=6)


class TrendRecommendation(APIModel):
    trend: TrendPublic
    reason: str
    relevance_score: float
    platform_connected: bool


class TrendRecommendationsResponse(APIModel):
    items: list[TrendRecommendation]
    generated_at: datetime
    provider_mode: str
    data_note: str


__all__ = [
    "TrendDetail",
    "TrendObservationPublic",
    "TrendOverview",
    "TrendPublic",
    "TrendRecommendation",
    "TrendRecommendationsResponse",
    "TrendRefreshRequest",
]
