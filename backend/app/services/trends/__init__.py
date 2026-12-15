from app.core.config import get_settings
from app.services.trends.base import (
    TrendContext,
    TrendProvider,
    TrendProviderError,
    TrendProviderNotConfiguredError,
    TrendSignal,
)
from app.services.trends.live import LiveTrendProvider
from app.services.trends.mock import MockTrendProvider


def provider_mode() -> str:
    return get_settings().trend_provider_mode


def get_trend_provider() -> TrendProvider:
    if provider_mode() == "mock":
        return MockTrendProvider()
    return LiveTrendProvider()


__all__ = [
    "LiveTrendProvider",
    "MockTrendProvider",
    "TrendContext",
    "TrendProvider",
    "TrendProviderError",
    "TrendProviderNotConfiguredError",
    "TrendSignal",
    "get_trend_provider",
    "provider_mode",
]
