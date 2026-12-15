from app.core.config import get_settings
from app.models import AdPlatform
from app.services.social.base import (
    ConnectedAccountData,
    ProviderNotConfiguredError,
    PublishContent,
    PublishError,
    PublishResult,
    SocialProvider,
    SocialProviderError,
)
from app.services.social.live import LiveSocialProvider
from app.services.social.mock import PLATFORM_LABELS, MockSocialProvider


def provider_mode() -> str:
    return get_settings().social_provider_mode


def get_provider(platform: AdPlatform) -> SocialProvider:
    if provider_mode() == "mock":
        return MockSocialProvider(platform)
    return LiveSocialProvider(platform)


def provider_is_available(platform: AdPlatform) -> bool:
    if provider_mode() == "mock":
        return True
    return False


__all__ = [
    "ConnectedAccountData",
    "LiveSocialProvider",
    "MockSocialProvider",
    "PLATFORM_LABELS",
    "ProviderNotConfiguredError",
    "PublishContent",
    "PublishError",
    "PublishResult",
    "SocialProvider",
    "SocialProviderError",
    "get_provider",
    "provider_is_available",
    "provider_mode",
]
