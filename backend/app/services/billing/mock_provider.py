import json
import uuid
from collections.abc import Mapping

from app.core.config import get_settings
from app.models import Organization, PlanTier
from app.services.billing.base import (
    BillingProvider,
    BillingProviderError,
    BillingWebhookEvent,
    CheckoutSession,
)


class MockBillingProvider(BillingProvider):
    """Development billing provider.

    No card is charged and no external invoice is created. The service activates
    the plan immediately so subscription flows can be exercised locally. The API
    and UI label this clearly as mock billing.
    """

    name = "mock-billing"
    is_mock = True
    data_note = (
        "Mock billing is active. Checkout activates the plan locally without charging a "
        "card. Configure a live payment provider before accepting real payments."
    )

    def create_checkout(
        self, organization: Organization, plan: PlanTier, currency: str
    ) -> CheckoutSession:
        return CheckoutSession(
            provider=self.name,
            external_ref=f"mock-checkout-{uuid.uuid4()}",
            checkout_url=None,
            is_mock=True,
        )

    def parse_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> BillingWebhookEvent:
        settings = get_settings()
        supplied = headers.get("x-mock-billing-secret", "")
        if not settings.billing_webhook_secret or supplied != settings.billing_webhook_secret:
            raise BillingProviderError("Invalid mock billing webhook secret.")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BillingProviderError("The billing webhook payload is malformed.") from exc
        if not isinstance(payload, dict):
            raise BillingProviderError("The billing webhook payload is invalid.")
        event_id = str(payload.get("event_id", "")).strip()
        event_type = str(payload.get("type", "")).strip()
        organization_id = str(payload.get("organization_id", "")).strip()
        external_ref = str(payload.get("external_ref", "")).strip()
        plan_value = str(payload.get("plan", "")).strip()
        if not event_id or not event_type or not organization_id or not external_ref:
            raise BillingProviderError("The billing webhook is missing required fields.")
        try:
            plan = PlanTier(plan_value)
        except ValueError as exc:
            raise BillingProviderError("The billing webhook contains an unknown plan.") from exc
        return BillingWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            organization_id=organization_id,
            plan=plan,
            external_ref=external_ref,
        )


__all__ = ["MockBillingProvider"]
