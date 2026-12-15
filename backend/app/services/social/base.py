from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.models import AdPlatform, SocialAccount


@dataclass(frozen=True)
class PublishContent:
    headline: str
    caption: str
    description: str
    cta: str
    hashtags: list[str]
    script: str | None = None


@dataclass(frozen=True)
class ConnectedAccountData:
    external_account_id: str
    account_name: str
    access_token: str
    refresh_token: str | None = None
    token_type: str = "Bearer"
    scopes: tuple[str, ...] = ()
    expires_at: datetime | None = None


@dataclass(frozen=True)
class PublishResult:
    external_post_id: str
    http_status: int = 200
    response_payload: dict[str, Any] | None = None


class SocialProviderError(Exception):
    """Base error raised by a social provider."""


class ProviderNotConfiguredError(SocialProviderError):
    """Raised when a provider cannot operate without platform credentials."""


class PublishError(SocialProviderError):
    """Raised when publishing to a platform fails."""


class SocialProvider(ABC):
    """Provider contract for OAuth connections and publishing.

    Providers are selected by platform and are deliberately isolated from the
    services that use them so real platform adapters can replace the mock
    implementation without changing business logic.
    """

    platform: AdPlatform
    name: str
    is_mock: bool

    @abstractmethod
    def authorize_url(self, *, organization_id: str, user_id: str, state: str) -> str:
        """Return the provider authorization URL for the OAuth redirect."""

    @abstractmethod
    def exchange_code(
        self, *, code: str, organization_id: str, user_id: str
    ) -> ConnectedAccountData:
        """Exchange an authorization code for tokens and account identity."""

    @abstractmethod
    def publish(
        self,
        *,
        account: SocialAccount,
        access_token: str,
        content: PublishContent,
    ) -> PublishResult:
        """Publish content and return the provider's external post identifier."""

    @abstractmethod
    def check_health(self, *, account: SocialAccount, access_token: str) -> None:
        """Validate that the stored credential still works."""

    def refresh_credentials(
        self, *, account: SocialAccount, refresh_token: str
    ) -> ConnectedAccountData:
        """Refresh OAuth credentials. Live adapters must override this."""
        raise ProviderNotConfiguredError(
            f"Token refresh is not implemented for {self.platform.value.title()} in this build."
        )


__all__ = [
    "ConnectedAccountData",
    "ProviderNotConfiguredError",
    "PublishContent",
    "PublishError",
    "PublishResult",
    "SocialProvider",
    "SocialProviderError",
]
