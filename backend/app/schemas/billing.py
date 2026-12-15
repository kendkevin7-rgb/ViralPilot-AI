from datetime import datetime
from typing import Any

from app.models.enums import InvoiceStatus, PlanTier, SubscriptionStatus
from app.schemas.common import APIModel


class InvoicePublic(APIModel):
    id: str
    number: str
    plan: PlanTier
    amount_cents: int
    currency: str
    status: InvoiceStatus
    provider: str
    external_ref: str | None
    period_start: datetime
    period_end: datetime | None
    paid_at: datetime | None
    line_items: list[dict[str, Any]]
    created_at: datetime


class BillingPlan(APIModel):
    plan: PlanTier
    label: str
    price_cents: int
    currency: str
    business_profiles: int
    team_members: int
    social_accounts: int
    ai_generations_per_month: int
    trend_intelligence: bool
    advanced_analytics: bool
    report_export: bool
    ai_assistant: bool
    is_current: bool


class UsageCounter(APIModel):
    used: int
    limit: int
    remaining: int


class AIUsageCounter(UsageCounter):
    period_start: datetime
    resets_at: datetime


class BillingUsage(APIModel):
    business_profiles: UsageCounter
    team_members: UsageCounter
    social_accounts: UsageCounter
    ai_generations: AIUsageCounter


class BillingOverview(APIModel):
    organization_id: str
    organization_name: str
    plan: PlanTier
    plan_label: str
    subscription_status: SubscriptionStatus
    provider_mode: str
    provider_name: str
    is_mock: bool
    data_note: str
    payment_note: str
    current_period_start: datetime
    current_period_end: datetime | None
    cancel_at_period_end: bool
    can_manage: bool
    usage: BillingUsage
    plans: list[BillingPlan]
    invoices: list[InvoicePublic]
    invoice_count: int


class BillingCheckoutRequest(APIModel):
    plan: PlanTier


class BillingCheckoutResponse(APIModel):
    plan: PlanTier
    activated: bool
    amount_cents: int
    currency: str
    provider: str
    is_mock: bool
    checkout_url: str | None
    invoice: InvoicePublic | None
    message: str


class BillingWebhookResult(APIModel):
    handled: bool
    event_type: str
    event_id: str
    message: str
