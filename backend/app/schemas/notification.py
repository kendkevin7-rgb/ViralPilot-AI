from datetime import datetime
from typing import Any

from app.models.enums import NotificationType
from app.schemas.common import APIModel


class NotificationPublic(APIModel):
    id: str
    type: NotificationType
    title: str
    body: str
    resource_type: str | None
    resource_id: str | None
    payload: dict[str, Any]
    read_at: datetime | None
    created_at: datetime


class NotificationList(APIModel):
    items: list[NotificationPublic]
    total: int
    unread_count: int
