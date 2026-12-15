import csv
import io
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import as_utc, utcnow
from app.models import (
    AdPlatform,
    AnalyticsSnapshot,
    AudienceInsight,
    EngagementMetric,
    MetricKind,
    Organization,
    PublishingJob,
    PublishingStatus,
    SocialAccount,
    SocialAccountStatus,
)
from app.schemas.analytics import (
    AnalyticsIngestResult,
    AnalyticsOverview,
    AnalyticsTotals,
    AudienceActivityResponse,
    AudienceSlotPublic,
    BestTimeSlot,
    BestTimesResponse,
    DailyPoint,
    MetricAvailability,
    PeakWindow,
    PlatformBreakdown,
    PostPerformance,
    PostPerformanceList,
)
from app.services import notification_service
from app.services.analytics import AnalyticsProviderError, build_provider

METRIC_FIELDS: dict[MetricKind, str] = {
    MetricKind.REACH: "reach",
    MetricKind.IMPRESSIONS: "impressions",
    MetricKind.VIEWS: "views",
    MetricKind.LIKES: "likes",
    MetricKind.COMMENTS: "comments",
    MetricKind.SHARES: "shares",
    MetricKind.SAVES: "saves",
    MetricKind.CLICKS: "clicks",
    MetricKind.CONVERSIONS: "conversions",
}
ENGAGEMENT_KINDS = (MetricKind.LIKES, MetricKind.COMMENTS, MetricKind.SHARES, MetricKind.SAVES)
SNAPSHOT_FIELDS = (
    "followers",
    "audience_gained",
    "reach",
    "impressions",
    "views",
    "likes",
    "comments",
    "shares",
    "saves",
    "clicks",
    "conversions",
    "engagements",
)
DAY_LABELS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _sum_optional(values: list[int | None]) -> int | None:
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _engagement_total(values: dict[str, int | None]) -> int | None:
    components = [values[field] for field in ("likes", "comments", "shares", "saves")]
    return _sum_optional(components)


def _rate(engagements: int | None, reach: int | None) -> float | None:
    if engagements is None or reach is None or reach <= 0:
        return None
    return round(engagements / reach * 100, 2)


def _totals_from_rows(rows: list[AnalyticsSnapshot]) -> AnalyticsTotals:
    values = {
        field: _sum_optional([getattr(row, field) for row in rows])
        for field in SNAPSHOT_FIELDS
    }
    values["engagements"] = _engagement_total(values)
    return AnalyticsTotals(**values)


def _delta(current: int | None, previous: int | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def _period(days: int) -> tuple[datetime, datetime, datetime]:
    now = utcnow()
    start = now - timedelta(days=days)
    previous_start = start - timedelta(days=days)
    return start, previous_start, now


def _org_timezone(organization: Organization) -> ZoneInfo:
    try:
        return ZoneInfo(organization.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _job_metric_map(
    db: Session, organization: Organization, start: datetime
) -> tuple[list[PublishingJob], dict[str, dict[MetricKind, int]]]:
    jobs = list(
        db.scalars(
            select(PublishingJob)
            .where(
                PublishingJob.organization_id == organization.id,
                PublishingJob.status == PublishingStatus.PUBLISHED,
                PublishingJob.published_at.is_not(None),
                PublishingJob.published_at >= start,
            )
            .order_by(PublishingJob.published_at.desc())
            .limit(500)
        ).all()
    )
    if not jobs:
        return [], {}
    rows = db.scalars(
        select(EngagementMetric)
        .where(
            EngagementMetric.organization_id == organization.id,
            EngagementMetric.publishing_job_id.in_([job.id for job in jobs]),
        )
        .order_by(EngagementMetric.captured_for_date.asc())
    ).all()
    latest: dict[str, dict[MetricKind, int]] = {}
    for row in rows:
        if row.publishing_job_id is None:
            continue
        latest.setdefault(row.publishing_job_id, {})[row.metric] = row.value
    return jobs, latest


def ingest(
    db: Session,
    organization: Organization,
    *,
    provider=None,
    days: int | None = None,
) -> AnalyticsIngestResult:
    settings = get_settings()
    provider = provider or build_provider()
    window = max(1, min(days or settings.analytics_ingest_days, 90))
    accounts = list(
        db.scalars(
            select(SocialAccount).where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.status == SocialAccountStatus.CONNECTED,
            )
        ).all()
    )
    snapshots_upserted = 0
    metrics_upserted = 0
    audience_slots_upserted = 0
    posts_processed = 0
    today = utcnow().date()

    try:
        for account in accounts:
            daily_rows = provider.fetch_account_daily(account, window)
            for point in daily_rows:
                snapshot = db.scalar(
                    select(AnalyticsSnapshot).where(
                        AnalyticsSnapshot.organization_id == organization.id,
                        AnalyticsSnapshot.platform == account.platform,
                        AnalyticsSnapshot.social_account_id == account.id,
                        AnalyticsSnapshot.snapshot_date == point.snapshot_date,
                    )
                )
                if snapshot is None:
                    snapshot = AnalyticsSnapshot(
                        organization_id=organization.id,
                        platform=account.platform,
                        social_account_id=account.id,
                        snapshot_date=point.snapshot_date,
                        provider=provider.name,
                        is_mock=provider.is_mock,
                    )
                    db.add(snapshot)
                snapshot.followers = point.followers
                snapshot.audience_gained = point.audience_gained
                snapshot.reach = point.reach
                snapshot.impressions = point.impressions
                snapshot.views = point.views
                snapshot.likes = point.likes
                snapshot.comments = point.comments
                snapshot.shares = point.shares
                snapshot.saves = point.saves
                snapshot.clicks = point.clicks
                snapshot.conversions = point.conversions
                snapshot.engagements = _engagement_total(
                    {
                        "likes": point.likes,
                        "comments": point.comments,
                        "shares": point.shares,
                        "saves": point.saves,
                    }
                )
                snapshot.provider = provider.name
                snapshot.is_mock = provider.is_mock
                snapshots_upserted += 1

            for slot in provider.fetch_audience_activity(account):
                insight = db.scalar(
                    select(AudienceInsight).where(
                        AudienceInsight.organization_id == organization.id,
                        AudienceInsight.platform == account.platform,
                        AudienceInsight.day_of_week == slot.day_of_week,
                        AudienceInsight.hour == slot.hour,
                    )
                )
                if insight is None:
                    insight = AudienceInsight(
                        organization_id=organization.id,
                        platform=account.platform,
                        day_of_week=slot.day_of_week,
                        hour=slot.hour,
                    )
                    db.add(insight)
                insight.score = slot.score
                insight.sample_size = slot.sample_size
                insight.source = provider.name
                insight.is_mock = provider.is_mock
                audience_slots_upserted += 1

        for account in accounts:
            latest = db.scalar(
                select(AnalyticsSnapshot)
                .where(
                    AnalyticsSnapshot.organization_id == organization.id,
                    AnalyticsSnapshot.social_account_id == account.id,
                    AnalyticsSnapshot.followers.is_not(None),
                )
                .order_by(AnalyticsSnapshot.snapshot_date.desc())
                .limit(1)
            )
            if latest is not None and latest.followers is not None:
                for threshold in (1000, 5000, 10000, 25000, 50000, 100000):
                    if latest.followers >= threshold:
                        notification_service.notify_follower_milestone(
                            db, account, threshold, latest.followers
                        )

        jobs, _ = _job_metric_map(db, organization, utcnow() - timedelta(days=window))
        account_by_id = {account.id: account for account in accounts}
        for job in jobs:
            account = account_by_id.get(job.social_account_id)
            if account is None:
                continue
            values = provider.fetch_post_metrics(account, job, window)
            for metric, value in values.items():
                existing = db.scalar(
                    select(EngagementMetric).where(
                        EngagementMetric.organization_id == organization.id,
                        EngagementMetric.publishing_job_id == job.id,
                        EngagementMetric.metric == metric,
                        EngagementMetric.captured_for_date == today,
                    )
                )
                if existing is None:
                    existing = EngagementMetric(
                        organization_id=organization.id,
                        platform=job.platform,
                        social_account_id=account.id,
                        publishing_job_id=job.id,
                        metric=metric,
                        value=value,
                        captured_for_date=today,
                        provider=provider.name,
                        is_mock=provider.is_mock,
                    )
                    db.add(existing)
                existing.value = value
                existing.provider = provider.name
                existing.is_mock = provider.is_mock
                metrics_upserted += 1
            posts_processed += 1
        db.commit()
    except AnalyticsProviderError as exc:
        db.rollback()
        raise AppError(
            503,
            "analytics_provider_not_configured",
            str(exc),
            details={"provider_mode": settings.analytics_provider_mode},
        ) from exc
    except Exception:
        db.rollback()
        raise

    return AnalyticsIngestResult(
        accounts_processed=len(accounts),
        posts_processed=posts_processed,
        snapshots_upserted=snapshots_upserted,
        metrics_upserted=metrics_upserted,
        audience_slots_upserted=audience_slots_upserted,
        provider_mode=settings.analytics_provider_mode,
        provider_name=provider.name,
        is_mock=provider.is_mock,
        data_note=provider.data_note,
        ingested_at=utcnow(),
    )


def overview(
    db: Session,
    organization: Organization,
    *,
    days: int = 30,
    platform: AdPlatform | None = None,
) -> AnalyticsOverview:
    settings = get_settings()
    provider = build_provider()
    window = max(1, min(days, 90))
    start, previous_start, _now = _period(window)
    query = select(AnalyticsSnapshot).where(
        AnalyticsSnapshot.organization_id == organization.id,
        AnalyticsSnapshot.snapshot_date >= start.date(),
    )
    if platform is not None:
        query = query.where(AnalyticsSnapshot.platform == platform)
    current_rows = list(db.scalars(query).all())
    previous_query = select(AnalyticsSnapshot).where(
        AnalyticsSnapshot.organization_id == organization.id,
        AnalyticsSnapshot.snapshot_date >= previous_start.date(),
        AnalyticsSnapshot.snapshot_date < start.date(),
    )
    if platform is not None:
        previous_query = previous_query.where(AnalyticsSnapshot.platform == platform)
    previous_rows = list(db.scalars(previous_query).all())

    current = _totals_from_rows(current_rows)
    previous = _totals_from_rows(previous_rows)
    deltas = {
        field: _delta(getattr(current, field), getattr(previous, field))
        for field in SNAPSHOT_FIELDS
    }

    daily_map: dict[date, list[AnalyticsSnapshot]] = {}
    for row in current_rows:
        daily_map.setdefault(row.snapshot_date, []).append(row)
    daily = [
        DailyPoint(
            date=day,
            values={
                field: _sum_optional([getattr(row, field) for row in rows])
                for field in SNAPSHOT_FIELDS
            }
            | {
                "engagements": _engagement_total(
                    {
                        field: _sum_optional([getattr(row, field) for row in rows])
                        for field in ("likes", "comments", "shares", "saves")
                    }
                )
            },
        )
        for day, rows in sorted(daily_map.items())
    ]

    jobs = list(
        db.scalars(
            select(PublishingJob).where(
                PublishingJob.organization_id == organization.id,
                PublishingJob.status == PublishingStatus.PUBLISHED,
                PublishingJob.published_at.is_not(None),
                PublishingJob.published_at >= start,
            )
        ).all()
    )
    post_counts: dict[AdPlatform, int] = {}
    for job in jobs:
        post_counts[job.platform] = post_counts.get(job.platform, 0) + 1

    platform_rows: dict[AdPlatform, list[AnalyticsSnapshot]] = {}
    for row in current_rows:
        platform_rows.setdefault(row.platform, []).append(row)
    platforms = []
    for platform_value, rows in sorted(platform_rows.items(), key=lambda item: item[0].value):
        totals = _totals_from_rows(rows)
        platforms.append(
            PlatformBreakdown(
                platform=platform_value,
                post_count=post_counts.get(platform_value, 0),
                totals=totals,
                engagement_rate=_rate(totals.engagements, totals.reach),
            )
        )

    availability = [
        MetricAvailability(
            metric=metric,
            available=any(getattr(row, field) is not None for row in current_rows),
        )
        for metric, field in METRIC_FIELDS.items()
    ]
    connected_accounts = len(
        db.scalars(
            select(SocialAccount).where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.status == SocialAccountStatus.CONNECTED,
            )
        ).all()
    )
    last_ingested_at = max((row.created_at for row in current_rows), default=None)

    if not current_rows:
        note = (
            f"{provider.data_note} No analytics have been ingested for this period yet. "
            "Connect a social account and refresh analytics."
        )
    else:
        note = (
            f"{provider.data_note} Metrics unavailable on a platform are shown as unavailable, "
            "not as zero. Metric definitions differ between platforms."
        )

    return AnalyticsOverview(
        organization_id=organization.id,
        days=window,
        provider_mode=settings.analytics_provider_mode,
        provider_name=provider.name,
        is_mock=provider.is_mock,
        data_note=note,
        has_data=bool(current_rows),
        generated_at=utcnow(),
        totals=current,
        previous_totals=previous,
        deltas=deltas,
        daily=daily,
        platforms=platforms,
        metric_availability=availability,
        last_ingested_at=last_ingested_at,
        published_posts=len(jobs),
        connected_accounts=connected_accounts,
    )


def posts(
    db: Session,
    organization: Organization,
    *,
    days: int = 30,
    limit: int = 10,
    order: str = "top",
) -> PostPerformanceList:
    provider = build_provider()
    start = utcnow() - timedelta(days=max(1, min(days, 90)))
    jobs, latest = _job_metric_map(db, organization, start)
    items: list[PostPerformance] = []
    for job in jobs:
        values = latest.get(job.id)
        if not values:
            continue
        engagements = _sum_optional([values.get(kind) for kind in ENGAGEMENT_KINDS])
        metrics_available = [kind for kind in MetricKind if kind in values]
        items.append(
            PostPerformance(
                job_id=job.id,
                platform=job.platform,
                headline=job.headline,
                account_name=job.social_account.account_name,
                published_at=job.published_at,
                engagements=engagements,
                reach=values.get(MetricKind.REACH),
                impressions=values.get(MetricKind.IMPRESSIONS),
                engagement_rate=_rate(engagements, values.get(MetricKind.REACH)),
                metrics_available=metrics_available,
                is_mock=provider.is_mock,
            )
        )
    items.sort(
        key=lambda item: (item.engagements or 0, item.engagement_rate or 0),
        reverse=order != "bottom",
    )
    selected = items[: max(1, min(limit, 50))]
    note = provider.data_note if selected else (
        "No published posts with analytics were found for this period."
    )
    return PostPerformanceList(
        order="bottom" if order == "bottom" else "top", items=selected, data_note=note
    )


def best_times(
    db: Session,
    organization: Organization,
    *,
    days: int = 90,
    limit: int = 8,
) -> BestTimesResponse:
    settings = get_settings()
    provider = build_provider()
    start = utcnow() - timedelta(days=max(7, min(days, 180)))
    jobs, latest = _job_metric_map(db, organization, start)
    timezone = _org_timezone(organization)
    grouped: dict[tuple[AdPlatform, int, int], list[int]] = {}
    for job in jobs:
        values = latest.get(job.id)
        if not values or job.published_at is None:
            continue
        engagements = _sum_optional([values.get(kind) for kind in ENGAGEMENT_KINDS])
        if engagements is None:
            continue
        local = as_utc(job.published_at).astimezone(timezone)
        grouped.setdefault((job.platform, local.weekday(), local.hour), []).append(engagements)

    total_posts = sum(len(values) for values in grouped.values())
    data_sufficient = total_posts >= 3
    slots: list[BestTimeSlot] = []
    if grouped:
        averages = {
            key: sum(values) / len(values) for key, values in grouped.items() if values
        }
        peak = max(averages.values(), default=0) or 1
        for (platform, day, hour), average in averages.items():
            slots.append(
                BestTimeSlot(
                    platform=platform,
                    day_of_week=day,
                    hour=hour,
                    score=round(average / peak * 100, 1),
                    sample_size=len(grouped[(platform, day, hour)]),
                    basis="historical_performance",
                    confidence=round(
                        min(0.9, 0.35 + 0.08 * len(grouped[(platform, day, hour)])), 2
                    ),
                )
            )
    elif data_sufficient is False:
        insights = list(
            db.scalars(
                select(AudienceInsight).where(AudienceInsight.organization_id == organization.id)
            ).all()
        )
        if insights:
            for insight in insights:
                slots.append(
                    BestTimeSlot(
                        platform=insight.platform,
                        day_of_week=insight.day_of_week,
                        hour=insight.hour,
                        score=round(insight.score, 1),
                        sample_size=insight.sample_size,
                        basis="audience_activity",
                        confidence=0.35,
                    )
                )
        else:
            platforms = list(
                dict.fromkeys(
                    db.scalars(
                        select(SocialAccount.platform).where(
                            SocialAccount.organization_id == organization.id,
                            SocialAccount.status == SocialAccountStatus.CONNECTED,
                        )
                    ).all()
                )
            )
            defaults = ((1, 18), (3, 12), (5, 10), (0, 9))
            for platform in platforms[:3]:
                for day, hour in defaults:
                    slots.append(
                        BestTimeSlot(
                            platform=platform,
                            day_of_week=day,
                            hour=hour,
                            score=50.0,
                            sample_size=0,
                            basis="rule_of_thumb",
                            confidence=0.2,
                        )
                    )

    slots.sort(key=lambda slot: slot.score, reverse=True)
    selected = slots[: max(1, min(limit, 20))]
    disclaimer = (
        "Recommended times are statistical guidance based on available data and are not "
        "a guarantee of virality or reach."
    )
    if any(slot.basis != "historical_performance" for slot in selected):
        disclaimer += (
            " Some slots use modeled audience activity or transparent rules because "
            "historical post performance is still limited."
        )
    return BestTimesResponse(
        timezone=organization.timezone,
        data_sufficient=data_sufficient,
        disclaimer=disclaimer,
        provider_mode=settings.analytics_provider_mode,
        is_mock=provider.is_mock,
        slots=selected,
    )


def audience(
    db: Session, organization: Organization, *, platform: AdPlatform | None = None
) -> AudienceActivityResponse:
    provider = build_provider()
    query = select(AudienceInsight).where(AudienceInsight.organization_id == organization.id)
    if platform is not None:
        query = query.where(AudienceInsight.platform == platform)
    query = query.order_by(
        AudienceInsight.platform, AudienceInsight.day_of_week, AudienceInsight.hour
    )
    rows = list(db.scalars(query).all())
    slots = [
        AudienceSlotPublic(
            platform=row.platform,
            day_of_week=row.day_of_week,
            hour=row.hour,
            score=round(row.score, 1),
            sample_size=row.sample_size,
            is_mock=row.is_mock,
        )
        for row in rows
    ]
    peaks: list[PeakWindow] = []
    by_platform: dict[AdPlatform, list[AudienceInsight]] = {}
    for row in rows:
        by_platform.setdefault(row.platform, []).append(row)
    for platform_value, platform_rows in by_platform.items():
        for row in sorted(platform_rows, key=lambda item: item.score, reverse=True)[:3]:
            peaks.append(
                PeakWindow(
                    platform=platform_value,
                    day_of_week=row.day_of_week,
                    hour=row.hour,
                    score=round(row.score, 1),
                )
            )
    note = (
        f"{provider.data_note} Audience activity is modeled from weekday/hour slots and "
        "refreshed when analytics are ingested."
        if rows
        else "No audience activity data yet. Connect an account and ingest analytics."
    )
    return AudienceActivityResponse(slots=slots, peaks=peaks, data_note=note)


def report_csv(db: Session, organization: Organization, *, days: int = 30) -> str:
    overview_data = overview(db, organization, days=days)
    top_posts = posts(db, organization, days=days, limit=10, order="top")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ViralPilot AI analytics report"])
    writer.writerow(["Organization", organization.name])
    writer.writerow(["Generated at (UTC)", overview_data.generated_at.isoformat()])
    writer.writerow(["Period days", overview_data.days])
    writer.writerow(["Provider", overview_data.provider_name])
    writer.writerow(["Data note", overview_data.data_note])
    writer.writerow([])
    writer.writerow(["Metric", "Current period", "Previous period", "Change %"])
    for field in SNAPSHOT_FIELDS:
        writer.writerow(
            [
                field,
                getattr(overview_data.totals, field),
                getattr(overview_data.previous_totals, field),
                overview_data.deltas.get(field),
            ]
        )
    writer.writerow([])
    writer.writerow(["Date", *SNAPSHOT_FIELDS])
    for point in overview_data.daily:
        writer.writerow(
            [point.date.isoformat(), *[point.values.get(field) for field in SNAPSHOT_FIELDS]]
        )
    writer.writerow([])
    writer.writerow(["Platform", "Published posts", *SNAPSHOT_FIELDS, "Engagement rate %"])
    for item in overview_data.platforms:
        writer.writerow(
            [
                item.platform.value,
                item.post_count,
                *[getattr(item.totals, field) for field in SNAPSHOT_FIELDS],
                item.engagement_rate,
            ]
        )
    writer.writerow([])
    writer.writerow(
        ["Top posts", "Platform", "Account", "Published at", "Engagements", "Reach", "Rate %"]
    )
    for item in top_posts.items:
        writer.writerow(
            [
                item.headline,
                item.platform.value,
                item.account_name,
                item.published_at.isoformat() if item.published_at else "",
                item.engagements,
                item.reach,
                item.engagement_rate,
            ]
        )
    return buffer.getvalue()


__all__ = [
    "DAY_LABELS",
    "audience",
    "best_times",
    "ingest",
    "overview",
    "posts",
    "report_csv",
]
