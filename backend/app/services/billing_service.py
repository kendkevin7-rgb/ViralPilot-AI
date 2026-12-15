from collections.abc import Mapping
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.plans import PLAN_LABELS, PLAN_LIMITS, PLAN_PRICES_USD_CENTS, limits_for
from app.core.security import utcnow
from app.models import (
    BillingEvent,
    BusinessProfile,
    Invoice,
    InvoiceStatus,
    Organization,
    OrganizationMember,
    OrgRole,
    PlanTier,
    SocialAccount,
    SocialAccountStatus,
    Subscription,
    SubscriptionStatus,
    User,
)
from app.schemas.billing import (
    AIUsageCounter,
    BillingCheckoutResponse,
    BillingOverview,
    BillingPlan,
    BillingUsage,
    BillingWebhookResult,
    InvoicePublic,
    UsageCounter,
)
from app.services import ad_service, notification_service
from app.services.ai import build_provider as build_ai_provider
from app.services.audit import record_audit
from app.services.billing import BillingProviderError, build_provider


def _count(db: Session, model, *conditions) -> int:
    return int(db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)


def _connected_accounts(db: Session, organization_id: str) -> int:
    return _count(
        db,
        SocialAccount,
        SocialAccount.organization_id == organization_id,
        SocialAccount.status == SocialAccountStatus.CONNECTED,
    )


def _invoice_public(invoice: Invoice) -> InvoicePublic:
    return InvoicePublic.model_validate(invoice)


def _plan_catalog(current: PlanTier, currency: str) -> list[BillingPlan]:
    catalog: list[BillingPlan] = []
    for plan in (
        PlanTier.FREE,
        PlanTier.STARTER,
        PlanTier.PROFESSIONAL,
        PlanTier.BUSINESS,
        PlanTier.AGENCY,
    ):
        limits = PLAN_LIMITS[plan]
        catalog.append(
            BillingPlan(
                plan=plan,
                label=PLAN_LABELS[plan],
                price_cents=PLAN_PRICES_USD_CENTS[plan],
                currency=currency,
                business_profiles=limits.business_profiles,
                team_members=limits.team_members,
                social_accounts=limits.social_accounts,
                ai_generations_per_month=limits.ai_generations_per_month,
                trend_intelligence=limits.trend_intelligence,
                advanced_analytics=limits.advanced_analytics,
                report_export=limits.report_export,
                ai_assistant=limits.ai_assistant,
                is_current=plan == current,
            )
        )
    return catalog


def overview(
    db: Session, organization: Organization, user: User
) -> BillingOverview:
    settings = get_settings()
    provider = build_provider()
    subscription = organization.subscription
    if subscription is None:
        subscription = Subscription(
            organization_id=organization.id,
            plan=organization.plan,
            status=SubscriptionStatus.ACTIVE,
            provider="internal",
            current_period_start=utcnow(),
        )
        db.add(subscription)
        db.commit()
    limits = limits_for(organization.plan)
    profile_count = _count(
        db, BusinessProfile, BusinessProfile.organization_id == organization.id
    )
    member_count = _count(
        db, OrganizationMember, OrganizationMember.organization_id == organization.id
    )
    account_count = _connected_accounts(db, organization.id)
    ai_usage = ad_service.usage_snapshot(db, organization, build_ai_provider())
    invoices = list(
        db.scalars(
            select(Invoice)
            .where(Invoice.organization_id == organization.id)
            .order_by(Invoice.created_at.desc())
            .limit(24)
        ).all()
    )
    invoice_count = _count(db, Invoice, Invoice.organization_id == organization.id)
    payment_note = (
        "Mock billing: checkout activates plans locally without charging a card. "
        "No payment provider is connected."
        if provider.is_mock
        else "Payments are processed by the configured provider. Invoices reflect recorded "
        "provider events."
    )
    return BillingOverview(
        organization_id=organization.id,
        organization_name=organization.name,
        plan=organization.plan,
        plan_label=PLAN_LABELS[organization.plan],
        subscription_status=subscription.status,
        provider_mode=settings.billing_provider_mode,
        provider_name=provider.name,
        is_mock=provider.is_mock,
        data_note=provider.data_note,
        payment_note=payment_note,
        current_period_start=subscription.current_period_start,
        current_period_end=subscription.current_period_end,
        cancel_at_period_end=subscription.cancel_at_period_end,
        can_manage=db.scalar(
            select(OrganizationMember.id).where(
                OrganizationMember.organization_id == organization.id,
                OrganizationMember.user_id == user.id,
                OrganizationMember.role == OrgRole.OWNER,
            )
        )
        is not None,
        usage=BillingUsage(
            business_profiles=UsageCounter(
                used=profile_count,
                limit=limits.business_profiles,
                remaining=max(limits.business_profiles - profile_count, 0),
            ),
            team_members=UsageCounter(
                used=member_count,
                limit=limits.team_members,
                remaining=max(limits.team_members - member_count, 0),
            ),
            social_accounts=UsageCounter(
                used=account_count,
                limit=limits.social_accounts,
                remaining=max(limits.social_accounts - account_count, 0),
            ),
            ai_generations=AIUsageCounter(
                used=ai_usage.used,
                limit=ai_usage.limit,
                remaining=ai_usage.remaining,
                period_start=ai_usage.period_start,
                resets_at=ai_usage.resets_at,
            ),
        ),
        plans=_plan_catalog(organization.plan, settings.billing_currency),
        invoices=[_invoice_public(invoice) for invoice in invoices],
        invoice_count=invoice_count,
    )


def _ensure_downgrade_fits(db: Session, organization: Organization, target: PlanTier) -> None:
    limits = limits_for(target)
    checks = {
        "business_profiles": (
            _count(db, BusinessProfile, BusinessProfile.organization_id == organization.id),
            limits.business_profiles,
        ),
        "team_members": (
            _count(db, OrganizationMember, OrganizationMember.organization_id == organization.id),
            limits.team_members,
        ),
        "social_accounts": (
            _connected_accounts(db, organization.id),
            limits.social_accounts,
        ),
    }
    exceeded = {
        resource: {"used": used, "limit": limit}
        for resource, (used, limit) in checks.items()
        if used > limit
    }
    if exceeded:
        raise AppError(
            409,
            "plan_limit_exceeded",
            (
                f"The {PLAN_LABELS[target]} plan does not support your current usage. "
                "Remove excess resources or choose a higher plan."
            ),
            details={"exceeded": exceeded},
        )


def _next_invoice_number(db: Session) -> str:
    year = utcnow().year
    prefix = f"VP-{year}-"
    count = int(
        db.scalar(
            select(func.count())
            .select_from(Invoice)
            .where(Invoice.number.like(f"{prefix}%"))
        )
        or 0
    )
    return f"{prefix}{count + 1:05d}"


def _apply_plan(
    db: Session,
    organization: Organization,
    plan: PlanTier,
    provider_name: str,
    external_ref: str | None,
) -> Subscription:
    now = utcnow()
    organization.plan = plan
    subscription = organization.subscription
    if subscription is None:
        subscription = Subscription(organization_id=organization.id)
        db.add(subscription)
    subscription.plan = plan
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.provider = provider_name
    subscription.external_ref = external_ref
    subscription.current_period_start = now
    subscription.current_period_end = now + timedelta(days=30)
    subscription.cancel_at_period_end = False
    return subscription


def _create_invoice(
    db: Session,
    organization: Organization,
    plan: PlanTier,
    amount_cents: int,
    currency: str,
    provider_name: str,
    external_ref: str,
    *,
    paid: bool,
) -> Invoice:
    now = utcnow()
    invoice = Invoice(
        organization_id=organization.id,
        number=_next_invoice_number(db),
        plan=plan,
        amount_cents=amount_cents,
        currency=currency,
        status=InvoiceStatus.PAID if paid else InvoiceStatus.OPEN,
        provider=provider_name,
        external_ref=external_ref,
        period_start=now,
        period_end=now + timedelta(days=30),
        paid_at=now if paid else None,
        line_items=[
            {
                "description": f"ViralPilot AI {PLAN_LABELS[plan]} plan (monthly)",
                "amount_cents": amount_cents,
            }
        ],
    )
    db.add(invoice)
    return invoice


def checkout(
    db: Session,
    organization: Organization,
    user: User,
    plan: PlanTier,
    request=None,
) -> BillingCheckoutResponse:
    settings = get_settings()
    provider = build_provider()
    if plan == organization.plan:
        raise AppError(409, "plan_unchanged", "Your organization is already on this plan.")
    is_downgrade = (
        PLAN_PRICES_USD_CENTS[plan] < PLAN_PRICES_USD_CENTS[organization.plan]
        or plan == PlanTier.FREE
    )
    if is_downgrade:
        _ensure_downgrade_fits(db, organization, plan)
    try:
        session = provider.create_checkout(organization, plan, settings.billing_currency)
    except BillingProviderError as exc:
        raise AppError(
            503, "billing_provider_not_configured", str(exc)
        ) from exc

    amount = PLAN_PRICES_USD_CENTS[plan]
    invoice: Invoice | None = None
    if session.is_mock:
        if amount > 0:
            invoice = _create_invoice(
                db,
                organization,
                plan,
                amount,
                settings.billing_currency,
                session.provider,
                session.external_ref,
                paid=True,
            )
        _apply_plan(db, organization, plan, session.provider, session.external_ref)
        notification_service.notify_subscription_event(
            db,
            organization,
            f"Plan changed to {PLAN_LABELS[plan]}",
            (
                f"Your organization is now on the {PLAN_LABELS[plan]} plan. "
                "Mock billing mode: no card was charged."
            ),
            payload={"plan": plan.value, "mock": True},
        )
        record_audit(
            db,
            action="billing.plan_changed",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="organization",
            resource_id=organization.id,
            details={"plan": plan.value, "provider": session.provider, "mock": True},
            request=request,
        )
        db.commit()
        if invoice is not None:
            db.refresh(invoice)
        return BillingCheckoutResponse(
            plan=plan,
            activated=True,
            amount_cents=amount,
            currency=settings.billing_currency,
            provider=session.provider,
            is_mock=True,
            checkout_url=None,
            invoice=_invoice_public(invoice) if invoice else None,
            message=(
                f"{PLAN_LABELS[plan]} plan activated. Mock billing: no real payment was taken."
            ),
        )

    invoice = _create_invoice(
        db,
        organization,
        plan,
        amount,
        settings.billing_currency,
        session.provider,
        session.external_ref,
        paid=False,
    )
    subscription = organization.subscription
    if subscription is not None:
        subscription.provider = session.provider
        subscription.external_ref = session.external_ref
    record_audit(
        db,
        action="billing.checkout_started",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="invoice",
        details={"plan": plan.value, "provider": session.provider},
        request=request,
    )
    db.commit()
    db.refresh(invoice)
    return BillingCheckoutResponse(
        plan=plan,
        activated=False,
        amount_cents=amount,
        currency=settings.billing_currency,
        provider=session.provider,
        is_mock=False,
        checkout_url=session.checkout_url,
        invoice=_invoice_public(invoice),
        message="Complete payment in the provider checkout to activate this plan.",
    )


def handle_webhook(
    db: Session, headers: Mapping[str, str], body: bytes
) -> BillingWebhookResult:
    provider = build_provider()
    try:
        event = provider.parse_webhook(headers, body)
    except BillingProviderError as exc:
        raise AppError(
            400 if provider.is_mock else 503,
            "invalid_billing_webhook",
            str(exc),
        ) from exc
    duplicate = db.scalar(
        select(BillingEvent.id).where(
            BillingEvent.provider == provider.name,
            BillingEvent.event_id == event.event_id,
        )
    )
    if duplicate is not None:
        return BillingWebhookResult(
            handled=False,
            event_type=event.event_type,
            event_id=event.event_id,
            message="This billing event was already processed.",
        )
    organization = db.get(Organization, event.organization_id)
    if organization is None:
        raise AppError(404, "organization_not_found", "Organization not found.")
    db.add(
        BillingEvent(
            provider=provider.name,
            event_id=event.event_id,
            event_type=event.event_type,
            payload={"plan": event.plan.value, "external_ref": event.external_ref},
        )
    )
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.organization_id == organization.id,
            Invoice.provider == provider.name,
            Invoice.external_ref == event.external_ref,
        )
    )
    if invoice is None:
        raise AppError(404, "invoice_not_found", "Invoice for this billing event was not found.")
    changed = organization.plan != event.plan
    invoice.status = InvoiceStatus.PAID
    invoice.paid_at = utcnow()
    _apply_plan(db, organization, event.plan, provider.name, event.external_ref)
    if changed:
        notification_service.notify_subscription_event(
            db,
            organization,
            f"Plan changed to {PLAN_LABELS[event.plan]}",
            f"Your organization is now on the {PLAN_LABELS[event.plan]} plan.",
            payload={"plan": event.plan.value, "mock": provider.is_mock},
        )
    db.commit()
    return BillingWebhookResult(
        handled=True,
        event_type=event.event_type,
        event_id=event.event_id,
        message="Billing event processed.",
    )


__all__ = ["checkout", "handle_webhook", "overview"]
