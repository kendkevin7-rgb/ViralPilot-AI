from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from app.models import MetricKind, SocialAccount


class AnalyticsProviderError(Exception):
    """Raised when analytics data cannot be fetched from the configured provider."""


@dataclass(frozen=True)
class AccountDaily:
    snapshot_date: date
    followers: int | None
    audience_gained: int | None
    reach: int | None
    impressions: int | None
    views: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    saves: int | None
    clicks: int | None
    conversions: int | None


@dataclass(frozen=True)
class AudienceSlot:
    day_of_week: int
    hour: int
    score: float
    sample_size: int


class AnalyticsProvider(ABC):
    name: str
    is_mock: bool
    data_note: str

    @abstractmethod
    def fetch_account_daily(self, account: SocialAccount, days: int) -> list[AccountDaily]:
        """Return account-level daily metrics. None means unavailable, never zero."""

    @abstractmethod
    def fetch_post_metrics(self, account: SocialAccount, job, days: int) -> dict[MetricKind, int]:
        """Return the latest available metrics for one published post."""

    @abstractmethod
    def fetch_audience_activity(self, account: SocialAccount) -> list[AudienceSlot]:
        """Return audience activity scores for each weekday/hour slot."""


__all__ = [
    "AccountDaily",
    "AnalyticsProvider",
    "AnalyticsProviderError",
    "AudienceSlot",
]
