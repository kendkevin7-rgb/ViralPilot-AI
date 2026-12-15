from collections.abc import Mapping

from app.models import Organization, PlanTier
from app.services.billing.base import (
    BillingProvider,
    BillingProviderError,
    BillingWebhookEvent,
    CheckoutSession,
)


class LiveBillingProvider(BillingProvider):
    """Placeholder for a real payment provider.

    A live provider must support the target countries (including Rwanda) and be
    selected after compliance review. Until it is configured and verified, the
    API fails loudly instead of pretending a charge succeeded.
    """

    name = "live-billing"
    is_mock = False
    data_note = (
        "Live billing is not configured. Select and configure a payment provider that "
        "supports your target countries before switching BILLING_PROVIDER_MODE to live."
    )

    def _unavailable(self) -> None:
        raise BillingProviderError(
            "Live billing is not configured. Set BILLING_PROVIDER_MODE=mock for local "
            "development or configure an approved payment provider."
        )

    def create_checkout(
        self, organization: Organization, plan: PlanTier, currency: str
    ) -> CheckoutSession:
        self._unavailable()
        raise AssertionError("unreachable")

    def parse_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> BillingWebhookEvent:
        self._unavailable()
        raise AssertionError("unreachable")


__all__ = ["LiveBillingProvider"]
