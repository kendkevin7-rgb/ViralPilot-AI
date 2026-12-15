from app.models import MetricKind, SocialAccount
from app.services.analytics.base import (
    AccountDaily,
    AnalyticsProvider,
    AnalyticsProviderError,
    AudienceSlot,
)


class LiveAnalyticsProvider(AnalyticsProvider):
    """Placeholder for real platform analytics APIs.

    Live analytics requires approved platform permissions and credentials. It
    fails loudly instead of fabricating data.
    """

    name = "live-analytics"
    is_mock = False
    data_note = (
        "Live analytics is not configured. Add platform analytics credentials and "
        "implement the provider before switching ANALYTICS_PROVIDER_MODE to live."
    )

    def _unavailable(self) -> None:
        raise AnalyticsProviderError(
            "Live analytics requires approved platform analytics API credentials. "
            "Set ANALYTICS_PROVIDER_MODE=mock for local development."
        )

    def fetch_account_daily(self, account: SocialAccount, days: int) -> list[AccountDaily]:
        self._unavailable()
        return []

    def fetch_post_metrics(self, account: SocialAccount, job, days: int) -> dict[MetricKind, int]:
        self._unavailable()
        return {}

    def fetch_audience_activity(self, account: SocialAccount) -> list[AudienceSlot]:
        self._unavailable()
        return []


__all__ = ["LiveAnalyticsProvider"]
