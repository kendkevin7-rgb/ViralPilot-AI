from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass

from app.models import Organization, PlanTier


class BillingProviderError(Exception):
    """Raised when the billing provider cannot complete an operation."""


@dataclass(frozen=True)
class CheckoutSession:
    provider: str
    external_ref: str
    checkout_url: str | None
    is_mock: bool


@dataclass(frozen=True)
class BillingWebhookEvent:
    event_id: str
    event_type: str
    organization_id: str
    plan: PlanTier
    external_ref: str


class BillingProvider(ABC):
    name: str
    is_mock: bool
    data_note: str

    @abstractmethod
    def create_checkout(
        self, organization: Organization, plan: PlanTier, currency: str
    ) -> CheckoutSession:
        """Start a checkout. Live providers return a hosted checkout URL."""

    @abstractmethod
    def parse_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> BillingWebhookEvent:
        """Verify and normalize a provider webhook payload."""


__all__ = [
    "BillingProvider",
    "BillingProviderError",
    "BillingWebhookEvent",
    "CheckoutSession",
]
