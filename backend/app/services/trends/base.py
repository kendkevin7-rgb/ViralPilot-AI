from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.models import AdPlatform, TrendCategory, TrendDirection


class TrendProviderError(Exception):
    """Base error raised by a trend provider."""


class TrendProviderNotConfiguredError(TrendProviderError):
    """Raised when no live trend data source is configured."""


@dataclass(frozen=True)
class TrendContext:
    organization_id: str
    country: str
    city: str | None
    industry: str | None
    keywords: tuple[str, ...]
    platforms: tuple[AdPlatform, ...]


@dataclass(frozen=True)
class TrendSignal:
    platform: AdPlatform
    category: TrendCategory
    name: str
    growth_rate: float
    engagement_signal: float
    search_interest: float | None
    consistency: float
    data_points: int
    age_days: int
    direction: TrendDirection
    source: str
    is_mock: bool


class TrendProvider(ABC):
    """Provider contract for trend discovery.

    Providers return normalized signals. Scoring, relevance and persistence are
    handled by the trend service so adapters cannot inject unsupported claims.
    """

    name: str
    is_mock: bool

    @abstractmethod
    def fetch(self, context: TrendContext) -> list[TrendSignal]:
        """Return current trend signals for the requested context."""


__all__ = [
    "TrendContext",
    "TrendProvider",
    "TrendProviderError",
    "TrendProviderNotConfiguredError",
    "TrendSignal",
]
