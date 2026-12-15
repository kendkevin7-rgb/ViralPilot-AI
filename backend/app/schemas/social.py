from datetime import datetime

from app.models.enums import AdPlatform, SocialAccountStatus
from app.schemas.common import APIModel


class SocialAccountPublic(APIModel):
    id: str
    platform: AdPlatform
    account_name: str
    external_account_id: str
    status: SocialAccountStatus
    is_mock: bool
    last_error: str | None
    last_health_check_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SocialAccountOverview(APIModel):
    items: list[SocialAccountPublic]
    used: int
    limit: int
    remaining: int
    provider_mode: str


class ConnectStartResponse(APIModel):
    authorize_url: str
    is_mock: bool
    provider_mode: str
    platform: AdPlatform


__all__ = [
    "ConnectStartResponse",
    "SocialAccountOverview",
    "SocialAccountPublic",
]
