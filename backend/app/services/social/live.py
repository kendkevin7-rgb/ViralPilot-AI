from app.models import AdPlatform, SocialAccount
from app.services.social.base import (
    ConnectedAccountData,
    ProviderNotConfiguredError,
    PublishContent,
    PublishResult,
    SocialProvider,
)
from app.services.social.mock import PLATFORM_LABELS


class LiveSocialProvider(SocialProvider):
    """Placeholder for real platform OAuth and publishing adapters.

    Real integrations require approved developer apps, platform review and
    verified redirect URLs. Until those adapters are implemented and tested,
    live mode refuses to operate instead of pretending an integration works.
    """

    name = "live-oauth"
    is_mock = False

    def __init__(self, platform: AdPlatform) -> None:
        self.platform = platform

    def _not_configured(self) -> ProviderNotConfiguredError:
        label = PLATFORM_LABELS[self.platform]
        return ProviderNotConfiguredError(
            f"Live {label} OAuth is not enabled in this build. Approved developer app "
            "credentials and a reviewed redirect URL are required. Use mock mode for "
            "development, or implement and verify the live adapter before enabling it."
        )

    def authorize_url(self, *, organization_id: str, user_id: str, state: str) -> str:
        raise self._not_configured()

    def exchange_code(
        self, *, code: str, organization_id: str, user_id: str
    ) -> ConnectedAccountData:
        raise self._not_configured()

    def publish(
        self,
        *,
        account: SocialAccount,
        access_token: str,
        content: PublishContent,
    ) -> PublishResult:
        raise self._not_configured()

    def check_health(self, *, account: SocialAccount, access_token: str) -> None:
        raise self._not_configured()


__all__ = ["LiveSocialProvider"]
