import hashlib
import logging
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Request
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.core.crypto import SecretDecryptError, decrypt_secret
from app.core.errors import AppError
from app.core.security import as_utc, utcnow
from app.models import (
    AdProject,
    AdVariant,
    Organization,
    PublishingAttempt,
    PublishingAttemptStatus,
    PublishingJob,
    PublishingStatus,
    SocialAccount,
    SocialAccountStatus,
    User,
)
from app.schemas.publishing import (
    PublishingAccountRef,
    PublishingAttemptPublic,
    PublishingBulkCreate,
    PublishingJobCreate,
    PublishingJobDetail,
    PublishingJobPublic,
    PublishingOptions,
    PublishingVariantOption,
)
from app.services import notification_service
from app.services.audit import record_audit
from app.services.social import (
    PublishContent,
    SocialProviderError,
    get_provider,
    provider_mode,
)
from app.services.social_service import serialize_account

logger = logging.getLogger("viralpilot.publishing")


def _to_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return as_utc(value)


def _attempt_public(attempt: PublishingAttempt) -> PublishingAttemptPublic:
    return PublishingAttemptPublic(
        id=attempt.id,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        error=attempt.error,
        http_status=attempt.http_status,
        started_at=_to_utc(attempt.started_at),
        finished_at=_to_utc(attempt.finished_at),
    )


def serialize_job(job: PublishingJob, *, include_attempts: bool = False) -> PublishingJobPublic:
    account = job.social_account
    payload: dict = {
        "id": job.id,
        "platform": job.platform,
        "status": job.status,
        "scheduled_for": _to_utc(job.scheduled_for),
        "timezone": job.timezone,
        "account": PublishingAccountRef(
            id=account.id,
            account_name=account.account_name,
            platform=account.platform,
            is_mock=account.is_mock,
        ),
        "ad_project_id": job.ad_project_id,
        "ad_variant_id": job.ad_variant_id,
        "headline": job.headline,
        "caption": job.caption,
        "description": job.description,
        "cta": job.cta,
        "hashtags": list(job.hashtags or []),
        "script": job.script,
        "attempt_count": job.attempt_count,
        "max_attempts": job.max_attempts,
        "next_retry_at": _to_utc(job.next_retry_at),
        "external_post_id": job.external_post_id,
        "last_error": job.last_error,
        "published_at": _to_utc(job.published_at),
        "created_at": _to_utc(job.created_at),
        "updated_at": _to_utc(job.updated_at),
    }
    if include_attempts:
        return PublishingJobDetail(
            **payload,
            attempts=[_attempt_public(attempt) for attempt in job.attempts],
        )
    return PublishingJobPublic(**payload)


def _job_query():
    return select(PublishingJob).options(
        joinedload(PublishingJob.social_account).joinedload(SocialAccount.credential),
        selectinload(PublishingJob.attempts),
    )


def get_job(
    db: Session, organization_id: str, job_id: str, *, include_attempts: bool = True
) -> PublishingJob:
    job = db.scalar(
        _job_query().where(
            PublishingJob.id == job_id,
            PublishingJob.organization_id == organization_id,
        )
    )
    if job is None:
        raise AppError(404, "publishing_job_not_found", "Publishing job not found.")
    return job


def list_jobs(
    db: Session,
    organization: Organization,
    *,
    statuses: list[PublishingStatus] | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 200,
) -> list[PublishingJob]:
    query = (
        _job_query()
        .where(PublishingJob.organization_id == organization.id)
        .order_by(PublishingJob.scheduled_for.asc())
        .limit(min(limit, 500))
    )
    if statuses:
        query = query.where(PublishingJob.status.in_(statuses))
    if start is not None:
        query = query.where(PublishingJob.scheduled_for >= as_utc(start))
    if end is not None:
        query = query.where(PublishingJob.scheduled_for < as_utc(end))
    return list(db.scalars(query).unique().all())


def _get_variant(db: Session, organization_id: str, variant_id: str) -> AdVariant:
    variant = db.scalar(
        select(AdVariant)
        .join(AdProject, AdVariant.project_id == AdProject.id)
        .where(AdVariant.id == variant_id, AdProject.organization_id == organization_id)
        .options(joinedload(AdVariant.project))
    )
    if variant is None:
        raise AppError(404, "ad_variant_not_found", "Ad variation not found.")
    return variant


def create_jobs(
    db: Session,
    organization: Organization,
    user: User,
    payload: PublishingJobCreate,
    request: Request | None = None,
) -> list[PublishingJob]:
    variant = _get_variant(db, organization.id, payload.variant_id)
    if not variant.is_approved:
        raise AppError(
            409,
            "variant_not_approved",
            "Approve this ad variation before scheduling it for publishing.",
        )

    accounts = list(
        db.scalars(
            select(SocialAccount).where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.id.in_(payload.social_account_ids),
            )
        ).all()
    )
    by_id = {account.id: account for account in accounts}
    missing = [account_id for account_id in payload.social_account_ids if account_id not in by_id]
    if missing:
        raise AppError(
            404,
            "social_account_not_available",
            "One or more selected social accounts are unavailable.",
            details={"missing": missing},
        )
    unavailable = [
        account.id
        for account in accounts
        if account.status != SocialAccountStatus.CONNECTED
    ]
    if unavailable:
        raise AppError(
            409,
            "social_account_unavailable",
            "Reconnect disconnected accounts before scheduling to them.",
            details={"accounts": unavailable},
        )
    mismatched = [
        account.id for account in accounts if account.platform != variant.platform
    ]
    if mismatched:
        raise AppError(
            422,
            "platform_mismatch",
            "Each selected account must match the ad variation's platform.",
            details={
                "variant_platform": variant.platform.value,
                "accounts": mismatched,
            },
        )

    timezone_name = (payload.timezone or organization.timezone).strip()
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise AppError(422, "invalid_timezone", "Unknown timezone.") from exc

    scheduled_for = payload.scheduled_for.astimezone(UTC)
    settings = get_settings()
    project = variant.project

    jobs: list[PublishingJob] = []
    for account in accounts:
        if payload.idempotency_key:
            digest = hashlib.sha256(
                f"{organization.id}:{payload.idempotency_key}:{account.id}".encode()
            ).hexdigest()
        else:
            digest = uuid.uuid4().hex
        existing = db.scalar(
            select(PublishingJob).where(PublishingJob.idempotency_key == digest)
        )
        if existing is not None:
            if existing.organization_id != organization.id:
                raise AppError(409, "idempotency_conflict", "Idempotency key already in use.")
            jobs.append(existing)
            continue
        job = PublishingJob(
            organization_id=organization.id,
            social_account_id=account.id,
            ad_project_id=project.id,
            ad_variant_id=variant.id,
            created_by_id=user.id,
            platform=variant.platform,
            headline=variant.headline,
            caption=variant.caption,
            description=variant.description,
            cta=variant.cta,
            hashtags=list(variant.hashtags or []),
            script=variant.script,
            scheduled_for=scheduled_for,
            timezone=timezone_name,
            status=PublishingStatus.SCHEDULED,
            attempt_count=0,
            max_attempts=settings.publishing_max_attempts,
            idempotency_key=digest,
        )
        db.add(job)
        jobs.append(job)

    db.flush()
    record_audit(
        db,
        action="publishing.scheduled",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="publishing_job",
        resource_id=jobs[0].id if jobs else None,
        details={
            "job_ids": [job.id for job in jobs],
            "variant_id": variant.id,
            "platform": variant.platform.value,
            "account_ids": [account.id for account in accounts],
            "scheduled_for": scheduled_for.isoformat(),
            "timezone": timezone_name,
        },
        request=request,
    )
    db.commit()
    logger.info(
        "publishing.scheduled organization=%s jobs=%s platform=%s scheduled_for=%s",
        organization.id,
        len(jobs),
        variant.platform.value,
        scheduled_for.isoformat(),
    )
    return [get_job(db, organization.id, job.id, include_attempts=False) for job in jobs]


def create_bulk_jobs(
    db: Session,
    organization: Organization,
    user: User,
    payload: PublishingBulkCreate,
    request: Request | None = None,
) -> list[PublishingJob]:
    jobs: list[PublishingJob] = []
    for index, scheduled_for in enumerate(payload.scheduled_times):
        key = f"{payload.idempotency_key}-{index}" if payload.idempotency_key else None
        single = PublishingJobCreate(
            variant_id=payload.variant_id,
            social_account_ids=list(payload.social_account_ids),
            scheduled_for=scheduled_for,
            timezone=payload.timezone,
            idempotency_key=key,
        )
        jobs.extend(create_jobs(db, organization, user, single, request))
    logger.info(
        "publishing.bulk_scheduled organization=%s jobs=%s times=%s",
        organization.id,
        len(jobs),
        len(payload.scheduled_times),
    )
    return jobs


def options(db: Session, organization: Organization) -> PublishingOptions:
    variants = list(
        db.scalars(
            select(AdVariant)
            .join(AdProject, AdVariant.project_id == AdProject.id)
            .where(
                AdProject.organization_id == organization.id,
                AdVariant.is_approved.is_(True),
            )
            .options(joinedload(AdVariant.project))
            .order_by(AdProject.updated_at.desc())
            .limit(100)
        ).all()
    )
    accounts = list(
        db.scalars(
            select(SocialAccount)
            .where(
                SocialAccount.organization_id == organization.id,
                SocialAccount.status == SocialAccountStatus.CONNECTED,
            )
            .order_by(SocialAccount.created_at.asc())
        ).all()
    )
    return PublishingOptions(
        variants=[
            PublishingVariantOption(
                variant_id=variant.id,
                project_id=variant.project.id,
                product_name=variant.project.product_name,
                platform=variant.platform,
                headline=variant.headline,
                caption=variant.caption,
            )
            for variant in variants
        ],
        accounts=[serialize_account(account) for account in accounts],
        timezone=organization.timezone,
        provider_mode=provider_mode(),
    )


def cancel_job(
    db: Session,
    organization: Organization,
    user: User,
    job: PublishingJob,
    request: Request | None = None,
) -> PublishingJob:
    if job.status != PublishingStatus.SCHEDULED:
        raise AppError(
            409,
            "job_not_cancellable",
            f"This job cannot be cancelled while it is {job.status.value.lower()}.",
        )
    job.status = PublishingStatus.CANCELLED
    job.next_retry_at = None
    record_audit(
        db,
        action="publishing.cancelled",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="publishing_job",
        resource_id=job.id,
        details={"platform": job.platform.value},
        request=request,
    )
    db.commit()
    return get_job(db, organization.id, job.id)


def retry_job(
    db: Session,
    organization: Organization,
    user: User,
    job: PublishingJob,
    request: Request | None = None,
) -> PublishingJob:
    if job.status != PublishingStatus.FAILED:
        raise AppError(
            409,
            "job_not_retryable",
            "Only failed publishing jobs can be retried.",
        )
    settings = get_settings()
    job.status = PublishingStatus.SCHEDULED
    job.scheduled_for = utcnow()
    job.next_retry_at = None
    job.last_error = None
    job.max_attempts = job.attempt_count + settings.publishing_max_attempts
    record_audit(
        db,
        action="publishing.retry_requested",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="publishing_job",
        resource_id=job.id,
        details={"previous_attempts": job.attempt_count},
        request=request,
    )
    db.commit()
    return get_job(db, organization.id, job.id)


def _mark_failure(
    db: Session,
    job: PublishingJob,
    *,
    attempt_number: int,
    started_at: datetime,
    error: str,
    http_status: int | None = None,
    response_payload: dict | None = None,
) -> str:
    settings = get_settings()
    finished_at = utcnow()
    db.add(
        PublishingAttempt(
            job_id=job.id,
            attempt_number=attempt_number,
            status=PublishingAttemptStatus.FAILED,
            error=error,
            http_status=http_status,
            response_payload=response_payload,
            started_at=started_at,
            finished_at=finished_at,
        )
    )
    job.attempt_count = attempt_number
    job.last_error = error
    if attempt_number >= job.max_attempts:
        job.status = PublishingStatus.FAILED
        job.next_retry_at = None
        action = "publishing.failed"
        outcome = "failed"
        notification_service.notify_publish_failure(db, job, error)
    else:
        delay = min(
            settings.publishing_retry_base_seconds * (2 ** (attempt_number - 1)),
            settings.publishing_retry_max_seconds,
        )
        job.status = PublishingStatus.SCHEDULED
        job.next_retry_at = finished_at + timedelta(seconds=delay)
        action = "publishing.retrying"
        outcome = "retrying"
    record_audit(
        db,
        action=action,
        actor_user_id=None,
        organization_id=job.organization_id,
        resource_type="publishing_job",
        resource_id=job.id,
        details={
            "platform": job.platform.value,
            "attempt": attempt_number,
            "max_attempts": job.max_attempts,
            "error": error,
        },
    )
    db.commit()
    logger.warning(
        "publishing.%s job=%s attempt=%s/%s error=%s",
        outcome,
        job.id,
        attempt_number,
        job.max_attempts,
        error,
    )
    return outcome


def _execute_job(db: Session, job_id: str, provider_factory) -> str:
    job = db.scalar(
        _job_query().where(PublishingJob.id == job_id)
    )
    if job is None:
        logger.error("publishing.job_missing job=%s", job_id)
        return "failed"

    attempt_number = job.attempt_count + 1
    started_at = utcnow()
    account = job.social_account
    credential = account.credential if account is not None else None
    if account is None or account.status != SocialAccountStatus.CONNECTED or credential is None:
        return _mark_failure(
            db,
            job,
            attempt_number=attempt_number,
            started_at=started_at,
            error="The destination social account is not connected.",
        )

    try:
        access_token = decrypt_secret(credential.encrypted_access_token)
    except SecretDecryptError:
        account.status = SocialAccountStatus.NEEDS_REAUTH
        account.last_error = "Stored token could not be decrypted; reconnect this account."
        db.add(account)
        return _mark_failure(
            db,
            job,
            attempt_number=attempt_number,
            started_at=started_at,
            error="Stored social credential could not be decrypted.",
        )

    try:
        provider = provider_factory(job.platform)
    except SocialProviderError as exc:
        return _mark_failure(
            db,
            job,
            attempt_number=attempt_number,
            started_at=started_at,
            error=str(exc),
        )
    content = PublishContent(
        headline=job.headline,
        caption=job.caption,
        description=job.description,
        cta=job.cta,
        hashtags=list(job.hashtags or []),
        script=job.script,
    )
    try:
        result = provider.publish(
            account=account, access_token=access_token, content=content
        )
    except SocialProviderError as exc:
        return _mark_failure(
            db,
            job,
            attempt_number=attempt_number,
            started_at=started_at,
            error=str(exc),
        )
    except Exception as exc:  # pragma: no cover - defensive worker boundary
        logger.exception("publishing.unexpected_error job=%s", job.id)
        return _mark_failure(
            db,
            job,
            attempt_number=attempt_number,
            started_at=started_at,
            error=f"Unexpected provider error: {exc.__class__.__name__}",
        )

    finished_at = utcnow()
    job.status = PublishingStatus.PUBLISHED
    job.attempt_count = attempt_number
    job.external_post_id = result.external_post_id
    job.published_at = finished_at
    job.next_retry_at = None
    job.last_error = None
    db.add(
        PublishingAttempt(
            job_id=job.id,
            attempt_number=attempt_number,
            status=PublishingAttemptStatus.SUCCESS,
            http_status=result.http_status,
            response_payload=result.response_payload,
            started_at=started_at,
            finished_at=finished_at,
        )
    )
    notification_service.notify_publish_success(db, job)
    record_audit(
        db,
        action="publishing.published",
        actor_user_id=None,
        organization_id=job.organization_id,
        resource_type="publishing_job",
        resource_id=job.id,
        details={
            "platform": job.platform.value,
            "account_id": account.id,
            "external_post_id": result.external_post_id,
            "is_mock": account.is_mock,
            "attempt": attempt_number,
        },
    )
    db.commit()
    logger.info(
        "publishing.published job=%s platform=%s external_id=%s is_mock=%s",
        job.id,
        job.platform.value,
        result.external_post_id,
        account.is_mock,
    )
    return "published"


def recover_stale_jobs(db: Session, *, older_than_seconds: int = 600) -> int:
    threshold = utcnow() - timedelta(seconds=older_than_seconds)
    result = db.execute(
        update(PublishingJob)
        .where(
            PublishingJob.status == PublishingStatus.PUBLISHING,
            PublishingJob.updated_at < threshold,
        )
        .values(
            status=PublishingStatus.SCHEDULED,
            last_error="Recovered a publishing job left in progress by an interrupted worker.",
        )
    )
    db.commit()
    count = int(result.rowcount or 0)
    if count:
        logger.warning("publishing.recovered_stale_jobs count=%s", count)
    return count


def process_due_jobs(
    db: Session,
    *,
    limit: int | None = None,
    provider_factory=None,
    now: datetime | None = None,
) -> dict[str, int]:
    settings = get_settings()
    factory = provider_factory or get_provider
    now = now or utcnow()
    batch_size = limit or settings.publisher_batch_size
    due_ids = list(
        db.scalars(
            select(PublishingJob.id)
            .where(
                PublishingJob.status == PublishingStatus.SCHEDULED,
                PublishingJob.scheduled_for <= now,
                or_(
                    PublishingJob.next_retry_at.is_(None),
                    PublishingJob.next_retry_at <= now,
                ),
            )
            .order_by(PublishingJob.scheduled_for.asc())
            .limit(batch_size)
        ).all()
    )
    summary = {"processed": 0, "published": 0, "failed": 0, "retrying": 0, "skipped": 0}
    for job_id in due_ids:
        claimed = db.execute(
            update(PublishingJob)
            .where(
                PublishingJob.id == job_id,
                PublishingJob.status == PublishingStatus.SCHEDULED,
            )
            .values(status=PublishingStatus.PUBLISHING)
        ).rowcount
        db.commit()
        if not claimed:
            summary["skipped"] += 1
            continue
        summary["processed"] += 1
        try:
            outcome = _execute_job(db, job_id, factory)
        except Exception:  # pragma: no cover - worker boundary
            logger.exception("publishing.job_crash job=%s", job_id)
            db.rollback()
            outcome = "failed"
        summary[outcome] = summary.get(outcome, 0) + 1
    return summary


__all__ = [
    "cancel_job",
    "create_jobs",
    "get_job",
    "list_jobs",
    "options",
    "process_due_jobs",
    "recover_stale_jobs",
    "retry_job",
    "serialize_job",
]
