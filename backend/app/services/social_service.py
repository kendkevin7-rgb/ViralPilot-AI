import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import jwt
from fastapi import Request
from jwt import InvalidTokenError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.crypto import SecretDecryptError, decrypt_secret, encrypt_secret
from app.core.errors import AppError
from app.core.plans import limits_for
from app.core.security import as_utc, utcnow
from app.models import (
    AdPlatform,
    OAuthCredential,
    Organization,
    OrganizationMember,
    OrgRole,
    SocialAccount,
    SocialAccountStatus,
    User,
)
from app.schemas.social import ConnectStartResponse, SocialAccountOverview, SocialAccountPublic
from app.services import notification_service
from app.services.audit import record_audit
from app.services.social import (
    ProviderNotConfiguredError,
    SocialProviderError,
    get_provider,
    provider_mode,
)

logger = logging.getLogger("viralpilot.social")

_OAUTH_STATE_AUDIENCE = "viralpilot-ai-oauth-state"
_OAUTH_STATE_TYPE = "social_oauth"
_MANAGER_ROLES = {OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER}


@dataclass(frozen=True)
class OAuthState:
    organization_id: str
    user_id: str
    platform: AdPlatform


def _as_utc(value):
    return as_utc(value) if value is not None else None


def serialize_account(account: SocialAccount) -> SocialAccountPublic:
    return SocialAccountPublic(
        id=account.id,
        platform=account.platform,
        account_name=account.account_name,
        external_account_id=account.external_account_id,
        status=account.status,
        is_mock=account.is_mock,
        last_error=account.last_error,
        last_health_check_at=_as_utc(account.last_health_check_at),
        created_at=_as_utc(account.created_at),
        updated_at=_as_utc(account.updated_at),
    )


def active_account_count(db: Session, organization_id: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(SocialAccount)
            .where(
                SocialAccount.organization_id == organization_id,
                SocialAccount.status != SocialAccountStatus.DISCONNECTED,
            )
        )
        or 0
    )


def usage_snapshot(db: Session, organization: Organization) -> tuple[int, int, int]:
    used = active_account_count(db, organization.id)
    limit = limits_for(organization.plan).social_accounts
    return used, limit, max(limit - used, 0)


def overview(db: Session, organization: Organization) -> SocialAccountOverview:
    accounts = db.scalars(
        select(SocialAccount)
        .where(SocialAccount.organization_id == organization.id)
        .order_by(SocialAccount.created_at.asc())
    ).all()
    used, limit, remaining = usage_snapshot(db, organization)
    return SocialAccountOverview(
        items=[serialize_account(account) for account in accounts],
        used=used,
        limit=limit,
        remaining=remaining,
        provider_mode=provider_mode(),
    )


def list_accounts(db: Session, organization: Organization) -> list[SocialAccount]:
    return list(
        db.scalars(
            select(SocialAccount)
            .where(SocialAccount.organization_id == organization.id)
            .options(selectinload(SocialAccount.credential))
            .order_by(SocialAccount.created_at.asc())
        ).all()
    )


def get_account(db: Session, organization_id: str, account_id: str) -> SocialAccount:
    account = db.scalar(
        select(SocialAccount)
        .where(
            SocialAccount.id == account_id,
            SocialAccount.organization_id == organization_id,
        )
        .options(selectinload(SocialAccount.credential))
    )
    if account is None:
        raise AppError(404, "social_account_not_found", "Social account not found.")
    return account


def _create_state(organization_id: str, user_id: str, platform: AdPlatform) -> str:
    settings = get_settings()
    now = utcnow()
    payload = {
        "iss": settings.jwt_issuer,
        "aud": _OAUTH_STATE_AUDIENCE,
        "typ": _OAUTH_STATE_TYPE,
        "sub": user_id,
        "org": organization_id,
        "platform": platform.value,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.social_state_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_state(state: str) -> OAuthState:
    settings = get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            state,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=_OAUTH_STATE_AUDIENCE,
            issuer=settings.jwt_issuer,
        )
    except InvalidTokenError as exc:
        raise AppError(
            400,
            "invalid_oauth_state",
            "This connection link is invalid or has expired. Start the connection again.",
        ) from exc
    if payload.get("typ") != _OAUTH_STATE_TYPE:
        raise AppError(400, "invalid_oauth_state", "Invalid OAuth state.")
    try:
        platform = AdPlatform(payload.get("platform"))
    except (TypeError, ValueError) as exc:
        raise AppError(400, "invalid_oauth_state", "Invalid OAuth state platform.") from exc
    organization_id = payload.get("org")
    user_id = payload.get("sub")
    if not organization_id or not user_id:
        raise AppError(400, "invalid_oauth_state", "Invalid OAuth state.")
    return OAuthState(
        organization_id=str(organization_id), user_id=str(user_id), platform=platform
    )


def start_connection(
    db: Session,
    organization: Organization,
    user: User,
    platform: AdPlatform,
    request: Request | None = None,
) -> ConnectStartResponse:
    provider = get_provider(platform)
    existing_platform_account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.organization_id == organization.id,
            SocialAccount.platform == platform,
            SocialAccount.status != SocialAccountStatus.DISCONNECTED,
        )
    )
    if existing_platform_account is None:
        used, limit, _remaining = usage_snapshot(db, organization)
        if used >= limit:
            raise AppError(
                402,
                "plan_limit_reached",
                (
                    f"Your {organization.plan.value.title()} plan allows {limit} connected "
                    f"social accounts. Disconnect an account or upgrade to connect more."
                ),
                details={"used": used, "limit": limit},
            )

    state = _create_state(organization.id, user.id, platform)
    try:
        url = provider.authorize_url(
            organization_id=organization.id, user_id=user.id, state=state
        )
    except ProviderNotConfiguredError as exc:
        raise AppError(503, "provider_not_configured", str(exc)) from exc

    logger.info(
        "social.oauth.start organization=%s platform=%s mode=%s",
        organization.id,
        platform.value,
        provider_mode(),
    )
    return ConnectStartResponse(
        authorize_url=url,
        is_mock=provider.is_mock,
        provider_mode=provider_mode(),
        platform=platform,
    )


def complete_connection(
    db: Session,
    *,
    code: str,
    state: str,
    request: Request | None = None,
) -> SocialAccount:
    parsed = decode_state(state)
    organization = db.get(Organization, parsed.organization_id)
    if organization is None:
        raise AppError(400, "invalid_oauth_state", "Organization no longer exists.")
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization.id,
            OrganizationMember.user_id == parsed.user_id,
        )
    )
    if member is None or member.role not in _MANAGER_ROLES:
        raise AppError(
            403,
            "forbidden",
            "You no longer have permission to connect accounts in this organization.",
        )

    existing_platform_account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.organization_id == organization.id,
            SocialAccount.platform == parsed.platform,
            SocialAccount.status != SocialAccountStatus.DISCONNECTED,
        )
    )
    if existing_platform_account is None:
        used, limit, _remaining = usage_snapshot(db, organization)
        if used >= limit:
            raise AppError(
                402,
                "plan_limit_reached",
                (
                    f"Your {organization.plan.value.title()} plan allows {limit} connected "
                    "social accounts. Disconnect an account or upgrade to connect more."
                ),
                details={"used": used, "limit": limit},
            )

    provider = get_provider(parsed.platform)
    try:
        connected = provider.exchange_code(
            code=code,
            organization_id=organization.id,
            user_id=parsed.user_id,
        )
    except ProviderNotConfiguredError as exc:
        raise AppError(503, "provider_not_configured", str(exc)) from exc
    except SocialProviderError as exc:
        raise AppError(502, "provider_error", str(exc)) from exc

    account = db.scalar(
        select(SocialAccount)
        .where(
            SocialAccount.organization_id == organization.id,
            SocialAccount.platform == parsed.platform,
            SocialAccount.external_account_id == connected.external_account_id,
        )
        .options(selectinload(SocialAccount.credential))
    )
    if account is None:
        account = SocialAccount(
            organization_id=organization.id,
            platform=parsed.platform,
            account_name=connected.account_name,
            external_account_id=connected.external_account_id,
            status=SocialAccountStatus.CONNECTED,
            is_mock=provider.is_mock,
            connected_by_id=parsed.user_id,
        )
        db.add(account)
        db.flush()
    else:
        account.account_name = connected.account_name
        account.status = SocialAccountStatus.CONNECTED
        account.is_mock = provider.is_mock
        account.connected_by_id = parsed.user_id
        account.last_error = None

    encrypted_access = encrypt_secret(connected.access_token)
    encrypted_refresh = (
        encrypt_secret(connected.refresh_token) if connected.refresh_token else None
    )
    credential = account.credential
    if credential is None:
        credential = OAuthCredential(social_account_id=account.id)
        db.add(credential)
    credential.encrypted_access_token = encrypted_access
    credential.encrypted_refresh_token = encrypted_refresh
    credential.token_type = connected.token_type
    credential.scopes = list(connected.scopes)
    credential.expires_at = connected.expires_at
    credential.last_refreshed_at = utcnow()

    record_audit(
        db,
        action="social.connected",
        actor_user_id=parsed.user_id,
        organization_id=organization.id,
        resource_type="social_account",
        resource_id=account.id,
        details={
            "platform": parsed.platform.value,
            "account_name": connected.account_name,
            "is_mock": provider.is_mock,
        },
        request=request,
    )
    db.commit()
    logger.info(
        "social.connected organization=%s platform=%s account=%s is_mock=%s",
        organization.id,
        parsed.platform.value,
        account.id,
        provider.is_mock,
    )
    return get_account(db, organization.id, account.id)


def disconnect_account(
    db: Session,
    organization: Organization,
    user: User,
    account: SocialAccount,
    request: Request | None = None,
) -> SocialAccount:
    if account.status == SocialAccountStatus.DISCONNECTED and account.credential is None:
        return account
    account.status = SocialAccountStatus.DISCONNECTED
    account.last_error = None
    if account.credential is not None:
        db.delete(account.credential)
        account.credential = None
    notification_service.notify_account_disconnected(
        db, account, "The account was disconnected by a team member."
    )
    record_audit(
        db,
        action="social.disconnected",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="social_account",
        resource_id=account.id,
        details={"platform": account.platform.value, "account_name": account.account_name},
        request=request,
    )
    db.commit()
    db.refresh(account)
    return account


def check_account_health(
    db: Session,
    organization: Organization,
    user: User,
    account: SocialAccount,
    request: Request | None = None,
) -> SocialAccount:
    if account.status == SocialAccountStatus.DISCONNECTED:
        raise AppError(
            409,
            "account_disconnected",
            "Reconnect this account before running a health check.",
        )
    credential = account.credential
    if credential is None:
        account.status = SocialAccountStatus.NEEDS_REAUTH
        account.last_error = "No stored credential. Reconnect this account."
        record_audit(
            db,
            action="social.health_failed",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="social_account",
            resource_id=account.id,
            details={"reason": "missing_credential"},
            request=request,
        )
        db.commit()
        return account

    try:
        access_token = decrypt_secret(credential.encrypted_access_token)
    except SecretDecryptError:
        account.status = SocialAccountStatus.NEEDS_REAUTH
        account.last_error = "Stored token could not be decrypted with the current key."
        account.last_health_check_at = utcnow()
        record_audit(
            db,
            action="social.health_failed",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="social_account",
            resource_id=account.id,
            details={"reason": "decrypt_failed"},
            request=request,
        )
        db.commit()
        return account

    provider = get_provider(account.platform)
    try:
        provider.check_health(account=account, access_token=access_token)
    except ProviderNotConfiguredError as exc:
        raise AppError(503, "provider_not_configured", str(exc)) from exc
    except SocialProviderError as exc:
        account.status = SocialAccountStatus.NEEDS_REAUTH
        account.last_error = str(exc)
        account.last_health_check_at = utcnow()
        record_audit(
            db,
            action="social.health_failed",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="social_account",
            resource_id=account.id,
            details={"error": str(exc)},
            request=request,
        )
        db.commit()
        return account

    account.status = SocialAccountStatus.CONNECTED
    account.last_error = None
    account.last_health_check_at = utcnow()
    record_audit(
        db,
        action="social.health_checked",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="social_account",
        resource_id=account.id,
        details={"platform": account.platform.value, "is_mock": account.is_mock},
        request=request,
    )
    db.commit()
    db.refresh(account)
    return account


def refresh_account_tokens(
    db: Session,
    organization: Organization,
    user: User,
    account: SocialAccount,
    request: Request | None = None,
) -> SocialAccount:
    if account.status == SocialAccountStatus.DISCONNECTED:
        raise AppError(
            409,
            "account_disconnected",
            "Reconnect this account before refreshing its credentials.",
        )
    credential = account.credential
    if credential is None:
        raise AppError(
            409,
            "missing_credential",
            "No stored credential is available. Reconnect this account.",
        )
    if not credential.encrypted_refresh_token:
        raise AppError(
            409,
            "missing_refresh_token",
            "This connection has no refresh token. Reconnect the account to renew access.",
        )
    provider = get_provider(account.platform)
    try:
        refresh_token = decrypt_secret(credential.encrypted_refresh_token)
        refreshed = provider.refresh_credentials(
            account=account, refresh_token=refresh_token
        )
    except SecretDecryptError as exc:
        account.status = SocialAccountStatus.NEEDS_REAUTH
        account.last_error = "Stored refresh token could not be decrypted."
        db.commit()
        raise AppError(
            409,
            "credential_unreadable",
            "The stored credential could not be read. Reconnect this account.",
        ) from exc
    except ProviderNotConfiguredError as exc:
        raise AppError(503, "provider_not_configured", str(exc)) from exc
    except SocialProviderError as exc:
        raise AppError(502, "provider_error", str(exc)) from exc

    credential.encrypted_access_token = encrypt_secret(refreshed.access_token)
    if refreshed.refresh_token:
        credential.encrypted_refresh_token = encrypt_secret(refreshed.refresh_token)
    credential.token_type = refreshed.token_type
    credential.scopes = list(refreshed.scopes)
    credential.expires_at = refreshed.expires_at
    credential.last_refreshed_at = utcnow()
    account.status = SocialAccountStatus.CONNECTED
    account.last_error = None
    record_audit(
        db,
        action="social.tokens_refreshed",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="social_account",
        resource_id=account.id,
        details={"platform": account.platform.value, "is_mock": account.is_mock},
        request=request,
    )
    db.commit()
    db.refresh(account)
    return account


__all__ = [
    "active_account_count",
    "check_account_health",
    "complete_connection",
    "decode_state",
    "disconnect_account",
    "get_account",
    "list_accounts",
    "overview",
    "refresh_account_tokens",
    "serialize_account",
    "start_connection",
    "usage_snapshot",
]
