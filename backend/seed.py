"""Seed the ViralPilot AI database.

Usage (from backend/):
    python seed.py                             # super admin from .env (if configured)
    python seed.py --demo                      # demo account (non-production)
    python seed.py --demo --plan PROFESSIONAL  # unlock Professional-only modules locally
"""

import argparse
import sys
from datetime import timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.core.crypto import encrypt_secret
from app.core.database import SessionLocal
from app.core.security import hash_password, utcnow
from app.models import (
    AnalyticsSnapshot,
    AudienceInsight,
    BusinessProfile,
    Campaign,
    CampaignStatus,
    Notification,
    NotificationType,
    OAuthCredential,
    Organization,
    OrganizationMember,
    OrgRole,
    PlanTier,
    PlatformRole,
    SocialAccount,
    SocialAccountStatus,
    Subscription,
    SubscriptionStatus,
    User,
)
from app.services.auth_service import unique_organization_slug

settings = get_settings()
DEMO_EMAIL = "demo@viralpilot.ai"
DEMO_PASSWORD = "ViralPilot2026!"
DEMO_ORG = "Kigali Coffee Collective"


def upsert_superadmin() -> None:
    if not settings.superadmin_email or not settings.superadmin_password:
        print("Skipping super admin: SUPERADMIN_EMAIL / SUPERADMIN_PASSWORD not set.")
        return
    if len(settings.superadmin_password) < 10:
        print("SUPERADMIN_PASSWORD must be at least 10 characters. Skipping.")
        return
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == settings.superadmin_email.lower()))
        if user is None:
            user = User(
                email=settings.superadmin_email.lower(),
                full_name=settings.superadmin_name,
                password_hash=hash_password(settings.superadmin_password),
                platform_role=PlatformRole.SUPER_ADMIN,
                email_verified=True,
            )
            db.add(user)
            db.commit()
            print(f"Created super administrator: {user.email}")
        else:
            changed = False
            if user.platform_role != PlatformRole.SUPER_ADMIN:
                user.platform_role = PlatformRole.SUPER_ADMIN
                changed = True
            if changed:
                db.commit()
                print(f"Updated existing user to super administrator: {user.email}")
            else:
                print(f"Super administrator already exists: {user.email}")


def seed_demo(plan: PlanTier | None = None) -> None:
    if settings.is_production:
        print("Demo seed is disabled in production.")
        return
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is not None:
            if plan is not None:
                organization = db.scalar(
                    select(Organization)
                    .join(
                        OrganizationMember,
                        OrganizationMember.organization_id == Organization.id,
                    )
                    .where(OrganizationMember.user_id == user.id)
                    .order_by(Organization.created_at.asc())
                    .limit(1)
                )
                if organization is not None and organization.plan != plan:
                    organization.plan = plan
                    subscription = db.scalar(
                        select(Subscription).where(
                            Subscription.organization_id == organization.id
                        )
                    )
                    if subscription is not None:
                        subscription.plan = plan
                    db.commit()
                    print(f"Updated demo workspace plan to {plan.value}.")
                else:
                    print(f"Demo account already exists: {DEMO_EMAIL}")
            else:
                print(f"Demo account already exists: {DEMO_EMAIL}")
            return
        effective_plan = plan or PlanTier.FREE
        user = User(
            email=DEMO_EMAIL,
            full_name="Aline Uwase",
            password_hash=hash_password(DEMO_PASSWORD),
            email_verified=True,
        )
        organization = Organization(
            name=DEMO_ORG,
            slug=unique_organization_slug(db, DEMO_ORG),
            country="RW",
            timezone="Africa/Kigali",
            description="Specialty coffee roasted in Kigali.",
            plan=effective_plan,
        )
        db.add_all([user, organization])
        db.flush()
        db.add_all(
            [
                OrganizationMember(
                    organization_id=organization.id, user_id=user.id, role=OrgRole.OWNER
                ),
                Subscription(
                    organization_id=organization.id,
                    plan=effective_plan,
                    status=SubscriptionStatus.ACTIVE,
                    provider="internal",
                ),
                BusinessProfile(
                    organization_id=organization.id,
                    name=DEMO_ORG,
                    industry="Food & Beverage",
                    description=(
                        "Small-batch Rwandan specialty coffee for local and export customers."
                    ),
                    country="RW",
                    city="Kigali",
                    target_audience="Coffee lovers, cafes, and specialty food retailers",
                    brand_tone="conversational",
                    is_primary=True,
                ),
            ]
        )
        db.commit()
        _seed_demo_activity(db, user, organization)
        print(f"Created demo account: {DEMO_EMAIL} / {DEMO_PASSWORD}")



def _seed_demo_activity(db, user, organization) -> None:
    now = utcnow()
    accounts = []
    for platform, label in (("INSTAGRAM", "Instagram"), ("FACEBOOK", "Facebook")):
        account = SocialAccount(
            organization_id=organization.id,
            platform=platform,
            account_name=f"{DEMO_ORG} {label}",
            external_account_id=f"mock-{platform.lower()}-seed",
            status=SocialAccountStatus.CONNECTED,
            is_mock=True,
            connected_by_id=user.id,
            last_health_check_at=now,
        )
        db.add(account)
        db.flush()
        db.add(
            OAuthCredential(
                social_account_id=account.id,
                encrypted_access_token=encrypt_secret("mock-access-seed-demo"),
                encrypted_refresh_token=encrypt_secret("mock-refresh-seed-demo"),
                token_type="Bearer",
                scopes=["mock.read", "mock.publish"],
                expires_at=now + timedelta(days=30),
                last_refreshed_at=now,
            )
        )
        accounts.append(account)

    today = now.date()
    for day_offset in range(14, 0, -1):
        day = today - timedelta(days=day_offset)
        for index, account in enumerate(accounts):
            base = 420 + (14 - day_offset) * 18 + index * 35
            likes = base // 6
            comments = base // 40
            shares = base // 55
            saves = base // 30
            db.add(
                AnalyticsSnapshot(
                    organization_id=organization.id,
                    platform=account.platform,
                    social_account_id=account.id,
                    snapshot_date=day,
                    followers=1850 + (14 - day_offset) * 11 + index * 60,
                    audience_gained=12 + index * 4,
                    reach=base * 3,
                    impressions=base * 4,
                    views=base * 2,
                    likes=likes,
                    comments=comments,
                    shares=shares,
                    saves=saves,
                    clicks=base // 8,
                    conversions=base // 45,
                    engagements=likes + comments + shares + saves,
                    provider="seed-demo",
                    is_mock=True,
                )
            )

    for account in accounts:
        for day_of_week in range(7):
            for hour in range(24):
                score = 0.2
                if day_of_week in (1, 2, 3) and 7 <= hour <= 9:
                    score = 0.9
                elif day_of_week in (1, 2, 3) and 17 <= hour <= 20:
                    score = 0.8
                elif 11 <= hour <= 14:
                    score = 0.5
                db.add(
                    AudienceInsight(
                        organization_id=organization.id,
                        platform=account.platform,
                        day_of_week=day_of_week,
                        hour=hour,
                        score=score,
                        sample_size=120,
                        source="seed-demo",
                        is_mock=True,
                    )
                )

    db.add(
        Campaign(
            organization_id=organization.id,
            created_by_id=user.id,
            name="Rwanda Coffee Week",
            objective="SALES",
            status=CampaignStatus.ACTIVE,
            start_date=today - timedelta(days=3),
            end_date=today + timedelta(days=11),
            target_audience="Coffee lovers and office managers in Kigali",
            product_summary="Single-origin Rwandan coffee with free Kigali delivery.",
            budget_cents=150000,
            currency="RWF",
            notes="Seeded demo campaign. Results appear as posts are published.",
        )
    )
    db.add_all(
        [
            Notification(
                organization_id=organization.id,
                user_id=user.id,
                type=NotificationType.SUBSCRIPTION_EVENT,
                title="Demo workspace ready",
                body=(
                    "Your demo workspace includes mock analytics, campaigns "
                    "and connected accounts."
                ),
                payload={"is_mock": True},
            ),
            Notification(
                organization_id=organization.id,
                user_id=user.id,
                type=NotificationType.PERFORMANCE_MILESTONE,
                title="Instagram reached a new milestone",
                body="Your Instagram account passed 1,800 followers in the demo dataset.",
                payload={"is_mock": True, "followers": 1850},
            ),
        ]
    )
    db.add(
        Campaign(
            organization_id=organization.id,
            created_by_id=user.id,
            name="Weekend Roast Launch",
            objective="ENGAGEMENT",
            status=CampaignStatus.DRAFT,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=9),
            target_audience="Home brewers in Kigali",
            product_summary="Limited weekend roast batch.",
            budget_cents=50000,
            currency="RWF",
        )
    )
    db.commit()
    print("Seeded demo analytics, campaigns, accounts and notifications (mock data).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed ViralPilot AI data")
    parser.add_argument("--demo", action="store_true", help="Create a demo owner account")
    parser.add_argument(
        "--plan",
        choices=[tier.value for tier in PlanTier],
        help=(
            "Demo workspace plan; use PROFESSIONAL or above to unlock "
            "feature-gated modules locally"
        ),
    )
    args = parser.parse_args()
    if args.plan and not args.demo:
        parser.error("--plan requires --demo")

    from app.core.logging_config import configure_logging

    configure_logging(False)
    upsert_superadmin()
    if args.demo:
        seed_demo(PlanTier(args.plan) if args.plan else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
