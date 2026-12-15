from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.plans import has_feature
from app.models import (
    AdPlatform,
    AIUsageEvent,
    AssistantMessage,
    AssistantRole,
    BusinessProfile,
    Campaign,
    Organization,
    SocialAccount,
    SocialAccountStatus,
    TrendRecord,
    User,
)
from app.schemas.assistant import (
    AssistantContextSummary,
    AssistantEvidence,
    AssistantHistory,
    AssistantMessagePublic,
    AssistantReply,
)
from app.services import analytics_service
from app.services.ai import build_provider as build_ad_provider
from app.services.assistant import (
    AssistantAnswer,
    AssistantContext,
    AssistantProvider,
    AssistantProviderError,
    build_provider,
)
from app.services.audit import record_audit


def _primary_profile(db: Session, organization_id: str) -> BusinessProfile | None:
    profile = db.scalar(
        select(BusinessProfile).where(
            BusinessProfile.organization_id == organization_id,
            BusinessProfile.is_primary.is_(True),
        )
    )
    if profile is not None:
        return profile
    return db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.organization_id == organization_id)
        .order_by(BusinessProfile.created_at.asc())
    )


def build_context(db: Session, organization: Organization) -> AssistantContext:
    profile = _primary_profile(db, organization.id)
    accounts = list(
        db.scalars(
            select(SocialAccount).where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.status == SocialAccountStatus.CONNECTED,
            )
        ).all()
    )
    trends = list(
        db.scalars(
            select(TrendRecord)
            .where(TrendRecord.organization_id == organization.id)
            .order_by(TrendRecord.score.desc())
            .limit(6)
        ).all()
    )
    campaigns = list(
        db.scalars(
            select(Campaign)
            .where(Campaign.organization_id == organization.id)
            .order_by(Campaign.created_at.desc())
            .limit(5)
        ).all()
    )
    trend_dicts = [
        {
            "name": trend.name,
            "category": trend.category.value,
            "platform": trend.platform.value,
            "direction": trend.direction.value,
            "score": trend.score,
            "growth_rate": trend.growth_rate,
            "confidence": trend.confidence,
            "relevance": trend.relevance,
            "is_mock": trend.is_mock,
            "source": trend.source,
        }
        for trend in trends
    ]

    analytics = None
    best_times = None
    top_posts: list[dict] = []
    weak_posts: list[dict] = []
    published_posts = 0
    if has_feature(organization.plan, "advanced_analytics"):
        overview = analytics_service.overview(db, organization, days=30)
        slots = analytics_service.best_times(db, organization, days=90)
        top = analytics_service.posts(db, organization, days=90, limit=3, order="top")
        bottom = analytics_service.posts(db, organization, days=90, limit=3, order="bottom")
        top_ids = {item.job_id for item in top.items}
        analytics = {
            "has_data": overview.has_data,
            "days": overview.days,
            "is_mock": overview.is_mock,
            "provider": overview.provider_name,
            "totals": overview.totals.model_dump(),
            "previous_totals": overview.previous_totals.model_dump(),
            "published_posts": overview.published_posts,
            "platforms": [
                {
                    "platform": item.platform.value,
                    "post_count": item.post_count,
                    "totals": item.totals.model_dump(),
                    "engagement_rate": item.engagement_rate,
                }
                for item in overview.platforms
            ],
        }
        best_times = {
            "data_sufficient": slots.data_sufficient,
            "disclaimer": slots.disclaimer,
            "timezone": slots.timezone,
            "slots": [
                {
                    "platform": slot.platform.value,
                    "day_of_week": slot.day_of_week,
                    "hour": slot.hour,
                    "score": slot.score,
                    "sample_size": slot.sample_size,
                    "basis": slot.basis,
                }
                for slot in slots.slots
            ],
        }
        published_posts = overview.published_posts
        top_posts = [
            {
                "headline": item.headline,
                "platform": item.platform.value,
                "account_name": item.account_name,
                "engagements": item.engagements,
                "reach": item.reach,
                "engagement_rate": item.engagement_rate,
                "published_at": item.published_at.isoformat() if item.published_at else None,
            }
            for item in top.items
        ]
        weak_posts = [
            {
                "headline": item.headline,
                "platform": item.platform.value,
                "account_name": item.account_name,
                "engagements": item.engagements,
                "reach": item.reach,
                "engagement_rate": item.engagement_rate,
                "published_at": item.published_at.isoformat() if item.published_at else None,
            }
            for item in bottom.items
            if item.job_id not in top_ids
        ]

    gaps: list[str] = []
    if profile is None:
        gaps.append("No business profile has been created for this organization.")
    if not accounts:
        gaps.append("No social account is connected, so there is no account-level evidence.")
    if not trend_dicts:
        gaps.append("No trend records are stored yet; trend recommendations are unavailable.")
    if analytics is None or not analytics.get("has_data"):
        gaps.append("No analytics have been ingested yet; performance evidence is unavailable.")
    if published_posts < 3:
        gaps.append(
            f"Only {published_posts} published post(s) have analytics; patterns are not yet "
            "statistically reliable."
        )

    return AssistantContext(
        organization_name=profile.name if profile else organization.name,
        industry=profile.industry if profile else None,
        business_description=profile.description if profile else None,
        target_audience=profile.target_audience if profile else None,
        brand_tone=profile.brand_tone if profile else None,
        country=profile.country if profile else organization.country,
        timezone=organization.timezone,
        plan=organization.plan.value,
        connected_platforms=[account.platform.value for account in accounts],
        trends=trend_dicts,
        analytics=analytics,
        top_posts=top_posts,
        weak_posts=weak_posts,
        best_times=best_times,
        campaigns=[
            {
                "name": campaign.name,
                "status": campaign.status.value,
                "objective": campaign.objective.value,
                "start_date": campaign.start_date.isoformat(),
                "end_date": campaign.end_date.isoformat(),
                "budget_cents": campaign.budget_cents,
            }
            for campaign in campaigns
        ],
        published_posts=published_posts,
        data_gaps=gaps,
    )


def _ensure_quota(db: Session, organization: Organization) -> None:
    usage = build_ad_provider()
    from app.services import ad_service

    snapshot = ad_service.usage_snapshot(db, organization, usage)
    if snapshot.used + 1 > snapshot.limit:
        raise AppError(
            402,
            "plan_limit_reached",
            (
                f"Your {organization.plan.value.title()} plan allows {snapshot.limit} AI "
                f"interactions per month and {snapshot.remaining} remain. "
                "Upgrade the plan to continue using the assistant."
            ),
            details={"used": snapshot.used, "limit": snapshot.limit, "requested": 1},
        )


def ask(
    db: Session,
    organization: Organization,
    user: User,
    question: str,
    *,
    provider: AssistantProvider | None = None,
) -> AssistantReply:
    provider = provider or build_provider()
    _ensure_quota(db, organization)
    context = build_context(db, organization)
    try:
        answer: AssistantAnswer = provider.answer(question, context)
    except AssistantProviderError as exc:
        raise AppError(502, "assistant_provider_error", str(exc)) from exc

    user_message = AssistantMessage(
        organization_id=organization.id,
        user_id=user.id,
        role=AssistantRole.USER,
        content=question,
        evidence=[],
        data_gaps=[],
        suggested_actions=[],
        provider="user",
        is_mock=False,
    )
    assistant_message = AssistantMessage(
        organization_id=organization.id,
        user_id=user.id,
        role=AssistantRole.ASSISTANT,
        content=answer.content,
        evidence=answer.evidence,
        data_gaps=answer.data_gaps,
        suggested_actions=answer.suggested_actions,
        provider=provider.name,
        is_mock=provider.is_mock,
    )
    db.add(user_message)
    db.add(assistant_message)
    db.add(
        AIUsageEvent(
            organization_id=organization.id,
            user_id=user.id,
            platform="ASSISTANT",
            provider=provider.name,
        )
    )
    db.commit()
    db.refresh(assistant_message)
    return AssistantReply(
        id=assistant_message.id,
        question=question,
        answer=assistant_message.content,
        evidence=[AssistantEvidence(**item) for item in assistant_message.evidence],
        data_gaps=assistant_message.data_gaps,
        suggested_actions=assistant_message.suggested_actions,
        provider=assistant_message.provider,
        is_mock=assistant_message.is_mock,
        data_note=provider.data_note,
        created_at=assistant_message.created_at,
    )


def history(db: Session, organization: Organization, *, limit: int = 40) -> AssistantHistory:
    provider = build_provider()
    rows = list(
        db.scalars(
            select(AssistantMessage)
            .where(AssistantMessage.organization_id == organization.id)
            .order_by(AssistantMessage.created_at.desc())
            .limit(max(1, min(limit, 100)))
        ).all()
    )
    items = [
        AssistantMessagePublic(
            id=row.id,
            role=row.role,
            content=row.content,
            evidence=[AssistantEvidence(**item) for item in row.evidence],
            data_gaps=row.data_gaps,
            suggested_actions=row.suggested_actions,
            provider=row.provider,
            is_mock=row.is_mock,
            created_at=row.created_at,
        )
        for row in reversed(rows)
    ]
    return AssistantHistory(
        items=items,
        provider_mode="openai_compatible" if not provider.is_mock else "mock",
        provider_name=provider.name,
        is_mock=provider.is_mock,
        data_note=provider.data_note,
    )


def clear_history(
    db: Session, organization: Organization, user: User, request=None
) -> int:
    result = db.execute(
        delete(AssistantMessage).where(AssistantMessage.organization_id == organization.id)
    )
    record_audit(
        db,
        action="assistant.history_cleared",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="organization",
        resource_id=organization.id,
        details={"deleted": int(result.rowcount or 0)},
        request=request,
    )
    db.commit()
    return int(result.rowcount or 0)


def suggestions() -> list[str]:
    return [
        "What should I advertise today?",
        "Which trends are relevant to my business this week?",
        "Which hashtags should I use?",
        "What is the best time to publish?",
        "Why did my previous advertisement perform poorly?",
        "Which social network generates the most engagement?",
        "What content should I create this week?",
        "How can I improve my marketing strategy?",
    ]


def context_summary(db: Session, organization: Organization) -> AssistantContextSummary:
    provider = build_provider()
    context = build_context(db, organization)
    return AssistantContextSummary(
        business_profile_complete=context.industry is not None,
        connected_platforms=[AdPlatform(value) for value in context.connected_platforms],
        trend_count=len(context.trends),
        analytics_available=bool(context.analytics and context.analytics.get("has_data")),
        best_times_available=bool(context.best_times and context.best_times.get("slots")),
        published_posts=context.published_posts,
        campaign_count=len(context.campaigns),
        data_gaps=context.data_gaps,
        provider_name=provider.name,
        is_mock=provider.is_mock,
        data_note=provider.data_note,
    )


__all__ = [
    "ask",
    "build_context",
    "clear_history",
    "context_summary",
    "history",
    "suggestions",
]
