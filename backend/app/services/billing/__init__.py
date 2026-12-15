from app.core.config import get_settings
from app.services.billing.base import (
    BillingProvider,
    BillingProviderError,
    BillingWebhookEvent,
    CheckoutSession,
)
from app.services.billing.live_provider import LiveBillingProvider
from app.services.billing.mock_provider import MockBillingProvider


def build_provider() -> BillingProvider:
    settings = get_settings()
    if settings.billing_provider_mode == "live":
        return LiveBillingProvider()
    return MockBillingProvider()


__all__ = [
    "BillingProvider",
    "BillingProviderError",
    "BillingWebhookEvent",
    "CheckoutSession",
    "LiveBillingProvider",
    "MockBillingProvider",
    "build_provider",
]
