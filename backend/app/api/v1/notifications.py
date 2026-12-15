from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, OrgContext, get_org_context
from app.schemas.common import Message
from app.schemas.notification import NotificationList, NotificationPublic
from app.services import notification_service

router = APIRouter(prefix="/organizations/{organization_id}/notifications", tags=["Notifications"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]


@router.get("", response_model=NotificationList)
def list_notifications(
    ctx: MemberCtx,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    unread_only: bool = False,
) -> NotificationList:
    items, total, unread = notification_service.list_notifications(
        db, ctx.organization.id, ctx.user.id, limit=limit, unread_only=unread_only
    )
    return NotificationList(
        items=[NotificationPublic.model_validate(item) for item in items],
        total=total,
        unread_count=unread,
    )


@router.post("/{notification_id}/read", response_model=NotificationPublic)
def mark_notification_read(
    notification_id: str, ctx: MemberCtx, db: DbSession
) -> NotificationPublic:
    notification = notification_service.mark_read(
        db, ctx.organization.id, ctx.user.id, notification_id
    )
    return NotificationPublic.model_validate(notification)


@router.post("/read-all", response_model=Message)
def mark_all_notifications_read(ctx: MemberCtx, db: DbSession) -> Message:
    count = notification_service.mark_all_read(db, ctx.organization.id, ctx.user.id)
    return Message(message=f"Marked {count} notification(s) as read.")
