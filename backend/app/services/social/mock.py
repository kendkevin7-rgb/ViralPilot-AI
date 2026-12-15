import secrets
import uuid
from datetime import timedelta
from urllib.parse import urlencode

from app.core.config import get_settings
from app.core.security import utcnow
from app.models import AdPlatform, SocialAccount
from app.services.social.base import (
    ConnectedAccountData,
    PublishContent,
    PublishError,
    PublishResult,
    SocialProvider,
)

PLATFORM_LABELS: dict[AdPlatform, str] = {
    AdPlatform.INSTAGRAM: "Instagram",
    AdPlatform.FACEBOOK: "Facebook",
    AdPlatform.TIKTOK: "TikTok",
    AdPlatform.X: "X",
    AdPlatform.LINKEDIN: "LinkedIn",
    AdPlatform.WHATSAPP: "WhatsApp",
}


class MockSocialProvider(SocialProvider):
    """Simulated provider for development and automated tests.

    It never contacts a real platform. Every connection and publish result is
    clearly labelled as mock data through ``is_mock`` flags and identifiers.
    """

    name = "mock-social"
    is_mock = True

    def __init__(self, platform: AdPlatform) -> None:
        self.platform = platform

    def authorize_url(self, *, organization_id: str, user_id: str, state: str) -> str:
        settings = get_settings()
        query = urlencode({"code": f"mock-{self.platform.value.lower()}", "state": state})
        return (
            f"{settings.backend_base_url.rstrip('/')}{settings.api_v1_prefix}"
            f"/social-oauth/callback?{query}"
        )

    def exchange_code(
        self, *, code: str, organization_id: str, user_id: str
    ) -> ConnectedAccountData:
        if not code.startswith("mock-"):
            raise PublishError("Mock authorization code is invalid.")
        compact_org = organization_id.replace("-", "")[:12]
        return ConnectedAccountData(
            external_account_id=f"mock-{self.platform.value.lower()}-{compact_org}",
            account_name=f"{PLATFORM_LABELS[self.platform]} demo account",
            access_token=f"mock-access-{secrets.token_urlsafe(24)}",
            refresh_token=f"mock-refresh-{secrets.token_urlsafe(24)}",
            scopes=("mock.read", "mock.publish"),
            expires_at=utcnow() + timedelta(days=30),
        )

    def publish(
        self,
        *,
        account: SocialAccount,
        access_token: str,
        content: PublishContent,
    ) -> PublishResult:
        if not access_token:
            raise PublishError("No access token is available for this account.")
        external_id = f"mock_{self.platform.value.lower()}_{uuid.uuid4().hex[:12]}"
        return PublishResult(
            external_post_id=external_id,
            http_status=200,
            response_payload={
                "provider": self.name,
                "is_mock": True,
                "external_post_id": external_id,
                "note": "Simulated publish. No content was sent to a real platform.",
            },
        )

    def check_health(self, *, account: SocialAccount, access_token: str) -> None:
        if not access_token:
            raise PublishError("No access token is stored for this account.")

    def refresh_credentials(
        self, *, account: SocialAccount, refresh_token: str
    ) -> ConnectedAccountData:
        if not refresh_token:
            raise PublishError("No refresh token is stored for this account.")
        return ConnectedAccountData(
            external_account_id=account.external_account_id,
            account_name=account.account_name,
            access_token=f"mock-access-{secrets.token_urlsafe(24)}",
            refresh_token=f"mock-refresh-{secrets.token_urlsafe(24)}",
            scopes=("mock.read", "mock.publish"),
            expires_at=utcnow() + timedelta(days=30),
        )


__all__ = ["MockSocialProvider", "PLATFORM_LABELS"]
