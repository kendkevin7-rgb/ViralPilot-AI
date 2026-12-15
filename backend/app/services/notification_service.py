import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import OutgoingEmail, send_email
from app.core.security import utcnow
from app.models import (
    Notification,
    NotificationType,
    Organization,
    OrganizationMember,
    OrgRole,
    PublishingJob,
    PublishingStatus,
    SocialAccount,
    User,
)

logger = logging.getLogger("viralpilot.notifications")


def create(
    db: Session,
    organization_id: str,
    notification_type: NotificationType,
    title: str,
    body: str,
    *,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> Notification:
    notification = Notification(
        organization_id=organization_id,
        user_id=user_id,
        type=notification_type,
        title=title,
        body=body,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload or {},
    )
    db.add(notification)
    return notification


def _manager_emails(db: Session, organization_id: str) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(OrganizationMember, OrganizationMember.user_id == User.id)
            .where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role.in_([OrgRole.OWNER, OrgRole.ADMIN]),
                User.is_active.is_(True),
            )
        ).all()
    )


def email_managers(
    db: Session, organization_id: str, subject: str, body: str
) -> None:
    for user in _manager_emails(db, organization_id):
        try:
            send_email(OutgoingEmail(to=user.email, subject=subject, text_body=body))
        except Exception:
            logger.exception("notifications.email_failed to=%s subject=%s", user.email, subject)


def notify_publish_success(db: Session, job: PublishingJob) -> Notification:
    return create(
        db,
        job.organization_id,
        NotificationType.PUBLISH_SUCCESS,
        "Post published",
        (
            f"Your post '{job.headline[:120]}' was published to "
            f"{job.platform.value.title()} ({job.social_account.account_name})."
        ),
        resource_type="publishing_job",
        resource_id=job.id,
        payload={
            "platform": job.platform.value,
            "external_post_id": job.external_post_id,
            "is_mock": job.social_account.is_mock,
        },
    )


def notify_publish_failure(db: Session, job: PublishingJob, error: str) -> Notification:
    notification = create(
        db,
        job.organization_id,
        NotificationType.PUBLISH_FAILED,
        "Post failed to publish",
        (
            f"'{job.headline[:120]}' failed on {job.platform.value.title()} after "
            f"{job.attempt_count} attempt(s). Reason: {error[:300]}"
        ),
        resource_type="publishing_job",
        resource_id=job.id,
        payload={
            "platform": job.platform.value,
            "error": error,
            "attempts": job.attempt_count,
        },
    )
    email_managers(
        db,
        job.organization_id,
        subject=f"Publishing failed: {job.headline[:80]}",
        body=(
            f"ViralPilot AI could not publish '{job.headline}' to "
            f"{job.platform.value.title()} after {job.attempt_count} attempt(s).\n\n"
            f"Reason: {error}\n\n"
            "Open the Publishing page to review the job and retry it."
        ),
    )
    return notification


def notify_upcoming(db: Session, *, within_minutes: int = 60) -> int:
    now = utcnow()
    window_end = now + timedelta(minutes=within_minutes)
    jobs = list(
        db.scalars(
            select(PublishingJob).where(
                PublishingJob.status == PublishingStatus.SCHEDULED,
                PublishingJob.scheduled_for >= now,
                PublishingJob.scheduled_for <= window_end,
            )
        ).all()
    )
    created = 0
    for job in jobs:
        existing = db.scalar(
            select(Notification.id).where(
                Notification.organization_id == job.organization_id,
                Notification.type == NotificationType.UPCOMING_POST,
                Notification.resource_type == "publishing_job",
                Notification.resource_id == job.id,
            )
        )
        if existing is not None:
            continue
        create(
            db,
            job.organization_id,
            NotificationType.UPCOMING_POST,
            "Post scheduled soon",
            (
                f"'{job.headline[:120]}' is scheduled for "
                f"{job.scheduled_for.isoformat()} on {job.platform.value.title()}."
            ),
            resource_type="publishing_job",
            resource_id=job.id,
            payload={"scheduled_for": job.scheduled_for.isoformat()},
        )
        created += 1
    return created


def notify_account_disconnected(
    db: Session, account: SocialAccount, reason: str
) -> Notification:
    notification = create(
        db,
        account.organization_id,
        NotificationType.ACCOUNT_DISCONNECTED,
        "Social account disconnected",
        (
            f"{account.account_name} on {account.platform.value.title()} is no longer "
            f"connected. {reason}"
        ),
        resource_type="social_account",
        resource_id=account.id,
        payload={"platform": account.platform.value},
    )
    email_managers(
        db,
        account.organization_id,
        subject=f"Reconnect {account.platform.value.title()} account",
        body=(
            f"The {account.platform.value.title()} account '{account.account_name}' was "
            f"disconnected from ViralPilot AI. {reason}\n\n"
            "Reconnect it from Settings → Social accounts to resume scheduled publishing."
        ),
    )
    return notification


def notify_subscription_event(
    db: Session,
    organization: Organization,
    title: str,
    body: str,
    *,
    payload: dict[str, Any] | None = None,
) -> Notification:
    notification = create(
        db,
        organization.id,
        NotificationType.SUBSCRIPTION_EVENT,
        title,
        body,
        resource_type="organization",
        resource_id=organization.id,
        payload=payload,
    )
    email_managers(
        db,
        organization.id,
        subject=f"ViralPilot AI billing: {title}",
        body=body + "\n\nManage your plan on the Billing page.",
    )
    return notification


def notify_trend_discovery(
    db: Session, organization: Organization, trend
) -> Notification:
    cutoff = utcnow() - timedelta(hours=24)
    existing = db.scalar(
        select(Notification.id).where(
            Notification.organization_id == organization.id,
            Notification.type == NotificationType.TREND_DISCOVERY,
            Notification.resource_type == "trend",
            Notification.resource_id == trend.id,
            Notification.created_at >= cutoff,
        )
    )
    if existing is not None:
        return None
    return create(
        db,
        organization.id,
        NotificationType.TREND_DISCOVERY,
        "Rising trend detected",
        (
            f"{trend.name} on {trend.platform.value.title()} is {trend.direction.value.lower()} "
            f"with a score of {trend.score:.0f}/100. Review it in Trend Intelligence."
        ),
        resource_type="trend",
        resource_id=trend.id,
        payload={"platform": trend.platform.value, "score": trend.score},
    )


def notify_follower_milestone(
    db: Session, account: SocialAccount, threshold: int, followers: int
) -> Notification:
    title = f"{account.account_name} passed {threshold:,} followers"
    existing = db.scalar(
        select(Notification.id).where(
            Notification.organization_id == account.organization_id,
            Notification.type == NotificationType.PERFORMANCE_MILESTONE,
            Notification.title == title,
        )
    )
    if existing is not None:
        return None
    return create(
        db,
        account.organization_id,
        NotificationType.PERFORMANCE_MILESTONE,
        "Audience milestone",
        title + f" ({followers:,} followers on {account.platform.value.title()}).",
        resource_type="social_account",
        resource_id=account.id,
        payload={"threshold": threshold, "followers": followers},
    )


def list_notifications(
    db: Session,
    organization_id: str,
    user_id: str,
    *,
    limit: int = 50,
    unread_only: bool = False,
) -> tuple[list[Notification], int, int]:
    visibility = (
        (Notification.user_id.is_(None)) | (Notification.user_id == user_id)
    )
    base = select(Notification).where(
        Notification.organization_id == organization_id, visibility
    )
    if unread_only:
        base = base.where(Notification.read_at.is_(None))
    items = list(
        db.scalars(
            base.order_by(Notification.created_at.desc()).limit(max(1, min(limit, 100)))
        ).all()
    )
    total = len(
        db.scalars(
            select(Notification).where(
                Notification.organization_id == organization_id, visibility
            )
        ).all()
    )
    unread = len(
        db.scalars(
            select(Notification).where(
                Notification.organization_id == organization_id,
                visibility,
                Notification.read_at.is_(None),
            )
        ).all()
    )
    return items, total, unread


def mark_read(
    db: Session, organization_id: str, user_id: str, notification_id: str
) -> Notification:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.organization_id == organization_id,
            (Notification.user_id.is_(None)) | (Notification.user_id == user_id),
        )
    )
    if notification is None:
        from app.core.errors import AppError

        raise AppError(404, "notification_not_found", "Notification not found.")
    if notification.read_at is None:
        notification.read_at = utcnow()
    db.commit()
    return notification


def mark_all_read(db: Session, organization_id: str, user_id: str) -> int:
    now: datetime = utcnow()
    rows = list(
        db.scalars(
            select(Notification).where(
                Notification.organization_id == organization_id,
                (Notification.user_id.is_(None)) | (Notification.user_id == user_id),
                Notification.read_at.is_(None),
            )
        ).all()
    )
    for row in rows:
        row.read_at = now
    db.commit()
    return len(rows)


__all__ = [
    "create",
    "email_managers",
    "list_notifications",
    "mark_all_read",
    "mark_read",
    "notify_account_disconnected",
    "notify_follower_milestone",
    "notify_publish_failure",
    "notify_publish_success",
    "notify_subscription_event",
    "notify_trend_discovery",
    "notify_upcoming",
]
