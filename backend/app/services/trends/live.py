from app.services.trends.base import (
    TrendContext,
    TrendProvider,
    TrendProviderNotConfiguredError,
    TrendSignal,
)


class LiveTrendProvider(TrendProvider):
    """Placeholder for authorized trend data integrations.

    Real trend data requires authorized platform APIs or licensed data providers.
    This adapter fails explicitly instead of returning invented signals.
    """

    name = "live-trends"
    is_mock = False

    def fetch(self, context: TrendContext) -> list[TrendSignal]:
        raise TrendProviderNotConfiguredError(
            "No live trend data source is configured. Authorized platform APIs or "
            "licensed trend data providers are required. Use TREND_PROVIDER_MODE=mock "
            "for local development only."
        )


__all__ = ["LiveTrendProvider"]
