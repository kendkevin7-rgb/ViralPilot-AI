from app.core.config import get_settings
from app.services.analytics.base import (
    AccountDaily,
    AnalyticsProvider,
    AnalyticsProviderError,
    AudienceSlot,
)
from app.services.analytics.live_provider import LiveAnalyticsProvider
from app.services.analytics.mock_provider import (
    MACRO_METRICS,
    PLATFORM_METRICS,
    MockAnalyticsProvider,
)


def build_provider() -> AnalyticsProvider:
    settings = get_settings()
    if settings.analytics_provider_mode == "live":
        return LiveAnalyticsProvider()
    return MockAnalyticsProvider()


__all__ = [
    "AccountDaily",
    "AnalyticsProvider",
    "AnalyticsProviderError",
    "AudienceSlot",
    "LiveAnalyticsProvider",
    "MACRO_METRICS",
    "MockAnalyticsProvider",
    "PLATFORM_METRICS",
    "build_provider",
]
