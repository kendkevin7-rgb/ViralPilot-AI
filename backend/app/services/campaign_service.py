from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AdPlatform,
    Campaign,
    CampaignPost,
    EngagementMetric,
    MetricKind,
    Organization,
    PublishingJob,
    PublishingStatus,
    User,
)
from app.schemas.analytics import AnalyticsTotals, PlatformBreakdown
from app.schemas.campaign import (
    CampaignCreate,
    CampaignDetail,
    CampaignPostRef,
    CampaignPublic,
    CampaignResults,
    CampaignUpdate,
)
from app.services.audit import record_audit

ENGAGEMENT_KINDS = (MetricKind.LIKES, MetricKind.COMMENTS, MetricKind.SHARES, MetricKind.SAVES)
METRIC_FIELDS = (
    "reach",
    "impressions",
    "views",
    "likes",
    "comments",
    "shares",
    "saves",
    "clicks",
    "conversions",
)
PAID_DISCLAIMER = (
    "The budget field is a planning estimate. ViralPilot AI does not purchase paid "
    "advertising inventory or guarantee paid reach; attached posts are organic publishing."
)


def _sum_optional(values: list[int | None]) -> int | None:
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _get(db: Session, organization_id: str, campaign_id: str) -> Campaign:
    campaign = db.scalar(
        select(Campaign).where(
            Campaign.id == campaign_id, Campaign.organization_id == organization_id
        )
    )
    if campaign is None:
        raise AppError(404, "campaign_not_found", "Campaign not found.")
    return campaign


def _post_count(db: Session, campaign_id: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(CampaignPost)
            .where(CampaignPost.campaign_id == campaign_id)
        )
        or 0
    )


def _serialize(db: Session, campaign: Campaign) -> CampaignPublic:
    return CampaignPublic(
        id=campaign.id,
        name=campaign.name,
        objective=campaign.objective,
        status=campaign.status,
        start_date=campaign.start_date,
        end_date=campaign.end_date,
        target_audience=campaign.target_audience,
        product_summary=campaign.product_summary,
        budget_cents=campaign.budget_cents,
        currency=campaign.currency,
        notes=campaign.notes,
        post_count=_post_count(db, campaign.id),
        created_at=campaign.created_at,
        updated_at=campaign.updated_at,
    )


def list_campaigns(
    db: Session,
    organization: Organization,
    *,
    status=None,
    query: str | None = None,
    limit: int = 100,
) -> list[CampaignPublic]:
    statement = select(Campaign).where(Campaign.organization_id == organization.id)
    if status is not None:
        statement = statement.where(Campaign.status == status)
    if query:
        pattern = f"%{query.strip()}%"
        statement = statement.where(
            Campaign.name.ilike(pattern) | Campaign.target_audience.ilike(pattern)
        )
    rows = db.scalars(
        statement.order_by(Campaign.start_date.desc()).limit(max(1, min(limit, 200)))
    ).all()
    return [_serialize(db, campaign) for campaign in rows]


def _latest_metrics(
    db: Session, organization_id: str, job_ids: list[str]
) -> dict[str, dict[MetricKind, int]]:
    if not job_ids:
        return {}
    rows = list(
        db.scalars(
            select(EngagementMetric)
            .where(
                EngagementMetric.organization_id == organization_id,
                EngagementMetric.publishing_job_id.in_(job_ids),
            )
            .order_by(EngagementMetric.captured_for_date.asc())
        ).all()
    )
    latest: dict[str, dict[MetricKind, int]] = {}
    for row in rows:
        if row.publishing_job_id is None:
            continue
        latest.setdefault(row.publishing_job_id, {})[row.metric] = row.value
    return latest


def _results(
    db: Session, organization: Organization, jobs: list[PublishingJob]
) -> CampaignResults:
    metrics = _latest_metrics(db, organization.id, [job.id for job in jobs])
    total_values: dict[str, list[int | None]] = {field: [] for field in METRIC_FIELDS}
    platform_groups: dict[AdPlatform, list[PublishingJob]] = {}
    published_count = 0
    scheduled_count = 0
    failed_count = 0
    for job in jobs:
        platform_groups.setdefault(job.platform, []).append(job)
        if job.status == PublishingStatus.PUBLISHED:
            published_count += 1
        elif job.status == PublishingStatus.SCHEDULED:
            scheduled_count += 1
        elif job.status == PublishingStatus.FAILED:
            failed_count += 1
        values = metrics.get(job.id, {})
        for field in METRIC_FIELDS:
            total_values[field].append(values.get(MetricKind(field.upper())))
    totals_dict = {
        field: _sum_optional(values) for field, values in total_values.items()
    }
    component_values = [
        _sum_optional(total_values[field])
        for field in ("likes", "comments", "shares", "saves")
    ]
    present_components = [value for value in component_values if value is not None]
    totals_dict["engagements"] = sum(present_components) if present_components else None
    totals_dict["followers"] = None
    totals_dict["audience_gained"] = None
    totals = AnalyticsTotals(**totals_dict)

    platforms: list[PlatformBreakdown] = []
    for platform, platform_jobs in platform_groups.items():
        platform_metric_rows: dict[str, list[int | None]] = {
            field: [] for field in METRIC_FIELDS
        }
        for job in platform_jobs:
            values = metrics.get(job.id, {})
            for field in METRIC_FIELDS:
                platform_metric_rows[field].append(values.get(MetricKind(field.upper())))
        platform_dict = {
            field: _sum_optional(values) for field, values in platform_metric_rows.items()
        }
        components = [
            _sum_optional(platform_metric_rows[field])
            for field in ("likes", "comments", "shares", "saves")
        ]
        present = [value for value in components if value is not None]
        platform_dict["engagements"] = sum(present) if present else None
        platform_dict["followers"] = None
        platform_dict["audience_gained"] = None
        platform_totals = AnalyticsTotals(**platform_dict)
        rate = None
        if (
            platform_totals.engagements is not None
            and platform_totals.reach
            and platform_totals.reach > 0
        ):
            rate = round(platform_totals.engagements / platform_totals.reach * 100, 2)
        platforms.append(
            PlatformBreakdown(
                platform=platform,
                post_count=len(platform_jobs),
                totals=platform_totals,
                engagement_rate=rate,
            )
        )
    platforms.sort(key=lambda item: item.platform.value)

    rate = None
    if totals.engagements is not None and totals.reach and totals.reach > 0:
        rate = round(totals.engagements / totals.reach * 100, 2)
    note = (
        "Campaign results are aggregated from stored analytics for attached posts. "
        "Metrics unavailable on a platform are omitted rather than shown as zero."
        if metrics
        else (
            "No post analytics are stored for this campaign yet. Schedule and publish content, "
            "then ingest analytics to populate results."
        )
    )
    return CampaignResults(
        totals=totals,
        engagement_rate=rate,
        posts_count=len(jobs),
        published_count=published_count,
        scheduled_count=scheduled_count,
        failed_count=failed_count,
        platforms=platforms,
        data_note=note,
    )


def detail(db: Session, organization: Organization, campaign_id: str) -> CampaignDetail:
    campaign = _get(db, organization.id, campaign_id)
    links = list(
        db.scalars(
            select(CampaignPost)
            .where(CampaignPost.campaign_id == campaign.id)
            .order_by(CampaignPost.created_at.asc())
        ).all()
    )
    job_ids = [link.publishing_job_id for link in links]
    jobs = (
        list(
            db.scalars(select(PublishingJob).where(PublishingJob.id.in_(job_ids))).all()
        )
        if job_ids
        else []
    )
    jobs_by_id = {job.id: job for job in jobs}
    ordered_jobs = [jobs_by_id[job_id] for job_id in job_ids if job_id in jobs_by_id]
    base = _serialize(db, campaign)
    return CampaignDetail(
        **base.model_dump(),
        posts=[
            CampaignPostRef(
                job_id=job.id,
                platform=job.platform,
                status=job.status,
                headline=job.headline,
                scheduled_for=job.scheduled_for,
                published_at=job.published_at,
            )
            for job in ordered_jobs
        ],
        results=_results(db, organization, ordered_jobs),
        paid_disclaimer=PAID_DISCLAIMER,
    )


def _validate_dates(start: date, end: date) -> None:
    if end < start:
        raise AppError(422, "invalid_campaign_dates", "end_date must be on or after start_date.")


def create(
    db: Session,
    organization: Organization,
    user: User,
    payload: CampaignCreate,
    request=None,
) -> CampaignPublic:
    _validate_dates(payload.start_date, payload.end_date)
    campaign = Campaign(
        organization_id=organization.id,
        created_by_id=user.id,
        name=payload.name.strip(),
        objective=payload.objective,
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
        target_audience=payload.target_audience.strip(),
        product_summary=payload.product_summary,
        budget_cents=payload.budget_cents,
        currency=payload.currency,
        notes=payload.notes,
    )
    db.add(campaign)
    record_audit(
        db,
        action="campaign.created",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="campaign",
        details={"name": campaign.name, "objective": campaign.objective.value},
        request=request,
    )
    db.commit()
    db.refresh(campaign)
    return _serialize(db, campaign)


def update(
    db: Session,
    organization: Organization,
    user: User,
    campaign_id: str,
    payload: CampaignUpdate,
    request=None,
) -> CampaignPublic:
    campaign = _get(db, organization.id, campaign_id)
    data = payload.model_dump(exclude_unset=True)
    start = data.get("start_date", campaign.start_date)
    end = data.get("end_date", campaign.end_date)
    _validate_dates(start, end)
    for field, value in data.items():
        if field in {"name", "target_audience"} and isinstance(value, str):
            value = value.strip()
        setattr(campaign, field, value)
    record_audit(
        db,
        action="campaign.updated",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="campaign",
        resource_id=campaign.id,
        details={"fields": sorted(data.keys())},
        request=request,
    )
    db.commit()
    db.refresh(campaign)
    return _serialize(db, campaign)


def remove(
    db: Session,
    organization: Organization,
    user: User,
    campaign_id: str,
    request=None,
) -> None:
    campaign = _get(db, organization.id, campaign_id)
    db.delete(campaign)
    record_audit(
        db,
        action="campaign.deleted",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="campaign",
        resource_id=campaign.id,
        details={"name": campaign.name},
        request=request,
    )
    db.commit()


def attach_post(
    db: Session,
    organization: Organization,
    user: User,
    campaign_id: str,
    publishing_job_id: str,
    request=None,
) -> CampaignDetail:
    campaign = _get(db, organization.id, campaign_id)
    job = db.scalar(
        select(PublishingJob).where(
            PublishingJob.id == publishing_job_id,
            PublishingJob.organization_id == organization.id,
        )
    )
    if job is None:
        raise AppError(404, "publishing_job_not_found", "Publishing job not found.")
    existing = db.scalar(
        select(CampaignPost).where(
            CampaignPost.campaign_id == campaign.id,
            CampaignPost.publishing_job_id == job.id,
        )
    )
    if existing is None:
        db.add(CampaignPost(campaign_id=campaign.id, publishing_job_id=job.id))
        record_audit(
            db,
            action="campaign.post_attached",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="campaign",
            resource_id=campaign.id,
            details={"publishing_job_id": job.id, "platform": job.platform.value},
            request=request,
        )
        db.commit()
    return detail(db, organization, campaign.id)


def detach_post(
    db: Session,
    organization: Organization,
    user: User,
    campaign_id: str,
    publishing_job_id: str,
    request=None,
) -> CampaignDetail:
    campaign = _get(db, organization.id, campaign_id)
    result = db.execute(
        delete(CampaignPost).where(
            CampaignPost.campaign_id == campaign.id,
            CampaignPost.publishing_job_id == publishing_job_id,
        )
    )
    if not result.rowcount:
        raise AppError(404, "campaign_post_not_found", "This post is not attached to the campaign.")
    record_audit(
        db,
        action="campaign.post_detached",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="campaign",
        resource_id=campaign.id,
        details={"publishing_job_id": publishing_job_id},
        request=request,
    )
    db.commit()
    return detail(db, organization, campaign.id)


__all__ = [
    "attach_post",
    "create",
    "detail",
    "detach_post",
    "list_campaigns",
    "remove",
    "update",
]
