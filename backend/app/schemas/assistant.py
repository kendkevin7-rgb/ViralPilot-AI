from datetime import UTC, datetime

from pydantic import Field

from app.models.enums import AdPlatform, AssistantRole
from app.schemas.common import APIModel


class AssistantQuestion(APIModel):
    question: str = Field(min_length=3, max_length=1000)


class AssistantEvidence(APIModel):
    label: str
    value: str
    source: str


class AssistantMessagePublic(APIModel):
    id: str
    role: AssistantRole
    content: str
    evidence: list[AssistantEvidence]
    data_gaps: list[str]
    suggested_actions: list[str]
    provider: str
    is_mock: bool
    created_at: datetime


class AssistantReply(APIModel):
    id: str
    question: str
    answer: str
    evidence: list[AssistantEvidence]
    data_gaps: list[str]
    suggested_actions: list[str]
    provider: str
    is_mock: bool
    data_note: str
    created_at: datetime


class AssistantHistory(APIModel):
    items: list[AssistantMessagePublic]
    provider_mode: str
    provider_name: str
    is_mock: bool
    data_note: str


class AssistantSuggestions(APIModel):
    items: list[str]


class AssistantContextSummary(APIModel):
    business_profile_complete: bool
    connected_platforms: list[AdPlatform]
    trend_count: int
    analytics_available: bool
    best_times_available: bool
    published_posts: int
    campaign_count: int
    data_gaps: list[str]
    provider_name: str
    is_mock: bool
    data_note: str


def utc_timestamp() -> datetime:
    return datetime.now(UTC)
