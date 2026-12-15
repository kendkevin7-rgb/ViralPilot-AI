import re
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models import (
    AdPlatform,
    AdProject,
    BusinessProfile,
    Organization,
    SocialAccount,
    SocialAccountStatus,
    TrendCategory,
    TrendDirection,
    TrendObservation,
    TrendRecord,
    User,
)
from app.schemas.trends import (
    TrendDetail,
    TrendObservationPublic,
    TrendOverview,
    TrendPublic,
    TrendRecommendation,
    TrendRecommendationsResponse,
)
from app.services import notification_service
from app.services.audit import record_audit
from app.services.trends import (
    TrendContext,
    TrendProviderNotConfiguredError,
    TrendSignal,
    get_trend_provider,
    provider_mode,
)

MOCK_DATA_NOTE = (
    "Synthetic mock trend signals for workflow testing only. They are not real "
    "market data and must not be treated as evidence of virality."
)
LIVE_DATA_NOTE = (
    "Trend signals come from the configured data provider. Review coverage and "
    "source terms before acting on them."
)


def data_note() -> str:
    return MOCK_DATA_NOTE if provider_mode() == "mock" else LIVE_DATA_NOTE


def _tokenize(value: str | None) -> set[str]:
    if not value:
        return set()
    return {
        token
        for token in re.split(r"[^a-z0-9]+", value.lower())
        if len(token) >= 3
    }


def build_context(db: Session, organization: Organization) -> TrendContext:
    profile = db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.organization_id == organization.id)
        .order_by(BusinessProfile.is_primary.desc(), BusinessProfile.created_at.asc())
        .limit(1)
    )
    products = list(
        db.scalars(
            select(AdProject.product_name)
            .where(AdProject.organization_id == organization.id)
            .order_by(AdProject.created_at.desc())
            .limit(3)
        ).all()
    )
    keywords = tuple(
        value
        for value in [profile.industry if profile else None, *products]
        if value
    )
    return TrendContext(
        organization_id=organization.id,
        country=organization.country,
        city=profile.city if profile else None,
        industry=profile.industry if profile else None,
        keywords=keywords,
        platforms=tuple(AdPlatform),
    )


def _relevance(signal: TrendSignal, context: TrendContext) -> float:
    haystack = signal.name.lower()
    tokens: set[str] = set()
    for value in (context.industry, context.city, *context.keywords):
        tokens.update(_tokenize(value))
    hits = sum(1 for token in tokens if token in haystack)
    value = 45.0 + min(40.0, hits * 12.0)
    if context.industry and _tokenize(context.industry) & _tokenize(signal.name):
        value += 5.0
    return round(min(100.0, value), 1)


def _score(
    *,
    growth_rate: float,
    engagement_signal: float,
    search_interest: float | None,
    consistency: float,
    age_days: int,
    relevance: float,
) -> float:
    growth_component = max(0.0, min(100.0, 50.0 + growth_rate))
    freshness = max(0.0, min(100.0, 100.0 - age_days * 3.0))
    if search_interest is None:
        value = (
            growth_component * 0.32
            + engagement_signal * 0.22
            + consistency * 0.18
            + freshness * 0.16
            + relevance * 0.12
        )
    else:
        value = (
            growth_component * 0.30
            + engagement_signal * 0.20
            + search_interest * 0.14
            + consistency * 0.14
            + freshness * 0.12
            + relevance * 0.10
        )
    return round(value, 1)


def _confidence(data_points: int, is_mock: bool) -> float:
    base = min(0.92, 0.22 + data_points * 0.045)
    if is_mock:
        base *= 0.75
    return round(base, 2)


def _serialize(trend: TrendRecord) -> TrendPublic:
    return TrendPublic.model_validate(trend)


def _serialize_detail(trend: TrendRecord) -> TrendDetail:
    observations = sorted(trend.observations, key=lambda item: item.observed_at)[-30:]
    data = TrendPublic.model_validate(trend).model_dump()
    data["observations"] = [
        TrendObservationPublic.model_validate(observation) for observation in observations
    ]
    return TrendDetail(**data)


def refresh_trends(
    db: Session,
    organization: Organization,
    user: User,
    *,
    platforms: list[AdPlatform] | None = None,
    request=None,
) -> TrendOverview:
    context = build_context(db, organization)
    if platforms:
        context = TrendContext(
            organization_id=context.organization_id,
            country=context.country,
            city=context.city,
            industry=context.industry,
            keywords=context.keywords,
            platforms=tuple(dict.fromkeys(platforms)),
        )
    provider = get_trend_provider()
    try:
        signals = provider.fetch(context)
    except TrendProviderNotConfiguredError as exc:
        raise AppError(503, "trend_provider_not_configured", str(exc)) from exc

    now = datetime.now(UTC)
    created = 0
    updated = 0
    for signal in signals:
        relevance = _relevance(signal, context)
        score = _score(
            growth_rate=signal.growth_rate,
            engagement_signal=signal.engagement_signal,
            search_interest=signal.search_interest,
            consistency=signal.consistency,
            age_days=signal.age_days,
            relevance=relevance,
        )
        trend = db.scalar(
            select(TrendRecord)
            .where(
                TrendRecord.organization_id == organization.id,
                TrendRecord.platform == signal.platform,
                TrendRecord.category == signal.category,
                TrendRecord.name == signal.name,
            )
            .options(selectinload(TrendRecord.observations))
        )
        if trend is None:
            trend = TrendRecord(
                organization_id=organization.id,
                platform=signal.platform,
                category=signal.category,
                name=signal.name,
                country=organization.country,
                region=context.city,
                direction=signal.direction,
                score=score,
                growth_rate=signal.growth_rate,
                engagement_signal=signal.engagement_signal,
                search_interest=signal.search_interest,
                consistency=signal.consistency,
                relevance=relevance,
                confidence=_confidence(signal.data_points, signal.is_mock),
                data_points=signal.data_points,
                age_days=signal.age_days,
                source=signal.source,
                is_mock=signal.is_mock,
                first_seen_at=now,
                last_seen_at=now,
            )
            db.add(trend)
            created += 1
        else:
            trend.direction = signal.direction
            trend.score = score
            trend.growth_rate = signal.growth_rate
            trend.engagement_signal = signal.engagement_signal
            trend.search_interest = signal.search_interest
            trend.consistency = signal.consistency
            trend.relevance = relevance
            trend.confidence = _confidence(signal.data_points, signal.is_mock)
            trend.data_points = signal.data_points
            trend.age_days = signal.age_days
            trend.source = signal.source
            trend.is_mock = signal.is_mock
            trend.region = context.city
            trend.last_seen_at = now
            updated += 1
        db.add(
            TrendObservation(
                trend=trend,
                observed_at=now,
                score=score,
                growth_rate=signal.growth_rate,
                engagement_signal=signal.engagement_signal,
                search_interest=signal.search_interest,
                data_points=signal.data_points,
            )
        )

    record_audit(
        db,
        action="trends.refreshed",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="trend_record",
        details={
            "provider": provider.name,
            "is_mock": provider.is_mock,
            "platforms": [platform.value for platform in context.platforms],
            "created": created,
            "updated": updated,
        },
        request=request,
    )
    db.commit()
    top_rising = db.scalar(
        select(TrendRecord)
        .where(
            TrendRecord.organization_id == organization.id,
            TrendRecord.direction == TrendDirection.RISING,
            TrendRecord.score >= 70,
        )
        .order_by(TrendRecord.score.desc())
        .limit(1)
    )
    if top_rising is not None:
        notification_service.notify_trend_discovery(db, organization, top_rising)
        db.commit()
    return list_trends(db, organization, limit=200)


def list_trends(
    db: Session,
    organization: Organization,
    *,
    platform: AdPlatform | None = None,
    category: TrendCategory | None = None,
    direction: TrendDirection | None = None,
    country: str | None = None,
    query: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> TrendOverview:
    statement = (
        select(TrendRecord)
        .where(TrendRecord.organization_id == organization.id)
        .options(selectinload(TrendRecord.observations))
        .order_by(TrendRecord.score.desc(), TrendRecord.last_seen_at.desc())
        .limit(min(limit, 200))
    )
    if platform is not None:
        statement = statement.where(TrendRecord.platform == platform)
    if category is not None:
        statement = statement.where(TrendRecord.category == category)
    if direction is not None:
        statement = statement.where(TrendRecord.direction == direction)
    if country:
        statement = statement.where(TrendRecord.country == country.upper())
    if query:
        statement = statement.where(TrendRecord.name.ilike(f"%{query.strip()}%"))
    if start is not None:
        statement = statement.where(TrendRecord.last_seen_at >= start)
    if end is not None:
        statement = statement.where(TrendRecord.last_seen_at < end)
    trends = list(db.scalars(statement).unique().all())
    refreshed_at = max(
        (
            trend.last_seen_at.replace(tzinfo=UTC)
            if trend.last_seen_at.tzinfo is None
            else trend.last_seen_at.astimezone(UTC)
            for trend in trends
        ),
        default=None,
    )
    return TrendOverview(
        items=[_serialize(trend) for trend in trends],
        total=len(trends),
        provider_mode=provider_mode(),
        last_refreshed_at=refreshed_at,
        data_note=data_note(),
    )


def get_trend(db: Session, organization_id: str, trend_id: str) -> TrendRecord:
    trend = db.scalar(
        select(TrendRecord)
        .where(
            TrendRecord.organization_id == organization_id,
            TrendRecord.id == trend_id,
        )
        .options(selectinload(TrendRecord.observations))
    )
    if trend is None:
        raise AppError(404, "trend_not_found", "Trend not found.")
    return trend


def trend_detail(db: Session, organization_id: str, trend_id: str) -> TrendDetail:
    return _serialize_detail(get_trend(db, organization_id, trend_id))


def recommendations(
    db: Session, organization: Organization, *, limit: int = 6
) -> TrendRecommendationsResponse:
    trends = list(
        db.scalars(
            select(TrendRecord)
            .where(TrendRecord.organization_id == organization.id)
            .options(selectinload(TrendRecord.observations))
            .order_by(TrendRecord.score.desc())
            .limit(80)
        ).unique()
    )
    connected_platforms = set(
        db.scalars(
            select(SocialAccount.platform).where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.status == SocialAccountStatus.CONNECTED,
            )
        ).all()
    )
    context = build_context(db, organization)
    ranked = sorted(
        trends,
        key=lambda trend: (trend.relevance * 0.6 + trend.score * 0.4),
        reverse=True,
    )[: max(1, min(limit, 20))]

    items: list[TrendRecommendation] = []
    for trend in ranked:
        reason_parts: list[str] = []
        if context.industry and _tokenize(context.industry) & _tokenize(trend.name):
            reason_parts.append(f"Matches your industry ({context.industry})")
        if context.city and context.city.lower() in trend.name.lower():
            reason_parts.append(f"Local to {context.city}")
        if trend.direction == TrendDirection.RISING:
            reason_parts.append(f"Rising {trend.growth_rate:+.1f}% in current signals")
        if trend.search_interest is None:
            reason_parts.append("Search interest unavailable")
        if trend.platform not in connected_platforms:
            reason_parts.append("Platform not connected")
        if not reason_parts:
            reason_parts.append("High composite score with moderate relevance")
        items.append(
            TrendRecommendation(
                trend=_serialize(trend),
                reason="; ".join(reason_parts[:3]),
                relevance_score=trend.relevance,
                platform_connected=trend.platform in connected_platforms,
            )
        )
    return TrendRecommendationsResponse(
        items=items,
        generated_at=datetime.now(UTC),
        provider_mode=provider_mode(),
        data_note=data_note(),
    )


__all__ = [
    "build_context",
    "data_note",
    "get_trend",
    "list_trends",
    "recommendations",
    "refresh_trends",
    "trend_detail",
]
