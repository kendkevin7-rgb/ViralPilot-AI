import logging
import re
import unicodedata
from datetime import datetime

from fastapi import Request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import (
    send_password_reset_email,
    send_verification_email,
)
from app.core.errors import AppError
from app.core.security import (
    as_utc,
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    token_expiry,
    utcnow,
    verify_password,
)
from app.models import (
    OneTimeToken,
    Organization,
    OrganizationMember,
    OrgRole,
    PlatformRole,
    RefreshToken,
    Subscription,
    SubscriptionStatus,
    TokenPurpose,
    User,
)
from app.schemas.auth import OrganizationMembershipInfo, RegisterRequest
from app.services.audit import client_ip, record_audit

logger = logging.getLogger("viralpilot.auth")
settings = get_settings()


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug or "organization"


def unique_organization_slug(db: Session, name: str) -> str:
    base = slugify(name)[:180]
    candidate = base
    counter = 1
    while db.scalar(select(Organization.id).where(Organization.slug == candidate)):
        counter += 1
        candidate = f"{base}-{counter}"
    return candidate


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower().strip()))


def issue_token_pair(
    db: Session, user: User, request: Request | None = None
) -> tuple[str, str, int]:
    access_token, _expires_at = create_access_token(user.id)
    refresh_raw = generate_opaque_token()
    refresh = RefreshToken(
        user_id=user.id,
        token_hash=hash_opaque_token(refresh_raw),
        expires_at=token_expiry("refresh"),
        user_agent=(request.headers.get("user-agent") or "")[:400] if request else None,
        ip_address=client_ip(request),
    )
    db.add(refresh)
    db.commit()
    return access_token, refresh_raw, settings.access_token_expire_minutes * 60


def membership_infos(db: Session, user: User) -> list[OrganizationMembershipInfo]:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user.id)
        .order_by(Organization.created_at.asc())
    ).all()
    return [
        OrganizationMembershipInfo(
            id=organization.id,
            name=organization.name,
            slug=organization.slug,
            role=role,
            plan=organization.plan.value,
        )
        for organization, role in rows
    ]


def register_user(db: Session, data: RegisterRequest, request: Request | None = None) -> User:
    if get_user_by_email(db, str(data.email)):
        raise AppError(
            409,
            "email_taken",
            "An account with this email address already exists.",
            {"field": "email"},
        )

    user = User(
        email=str(data.email).lower().strip(),
        full_name=data.full_name,
        password_hash=hash_password(data.password),
        platform_role=PlatformRole.USER,
    )
    organization = Organization(
        name=data.organization_name,
        slug=unique_organization_slug(db, data.organization_name),
        country=settings.default_country,
        timezone=settings.default_timezone,
    )
    db.add_all([user, organization])
    try:
        db.flush()
        db.add_all(
            [
                OrganizationMember(
                    organization_id=organization.id,
                    user_id=user.id,
                    role=OrgRole.OWNER,
                ),
                Subscription(
                    organization_id=organization.id,
                    plan=organization.plan,
                    status=SubscriptionStatus.ACTIVE,
                    provider="internal",
                ),
            ]
        )
        record_audit(
            db,
            action="auth.registered",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="user",
            resource_id=user.id,
            request=request,
        )
        record_audit(
            db,
            action="organization.created",
            actor_user_id=user.id,
            organization_id=organization.id,
            resource_type="organization",
            resource_id=organization.id,
            request=request,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            409, "registration_conflict", "The account could not be created. Try again."
        ) from exc

    verification_token = create_one_time_token(
        db, user, TokenPurpose.EMAIL_VERIFICATION, token_expiry("email_verification")
    )
    db.commit()
    try:
        send_verification_email(user.email, verification_token, user.full_name)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to send verification email to %s", user.email)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    if not user.is_active:
        raise AppError(403, "account_disabled", "This account has been disabled.")
    user.last_login_at = utcnow()
    db.commit()
    return user


def rotate_refresh_token(
    db: Session, refresh_raw: str, request: Request | None = None
) -> tuple[User, str, str, int]:
    token = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(refresh_raw))
    )
    if token is None:
        raise AppError(
            401, "invalid_refresh_token", "Your session has expired. Please sign in again."
        )

    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "invalid_refresh_token", "Your session is no longer valid.")

    if token.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        db.commit()
        logger.warning("Refresh token reuse detected for user %s", user.id)
        raise AppError(
            401, "token_reuse_detected", "Your session is no longer valid. Please sign in again."
        )

    if as_utc(token.expires_at) <= utcnow():
        raise AppError(
            401, "expired_refresh_token", "Your session has expired. Please sign in again."
        )

    token.revoked_at = utcnow()
    db.add(token)
    db.commit()

    access_token, new_refresh, expires_in = issue_token_pair(db, user, request)
    return user, access_token, new_refresh, expires_in


def revoke_refresh_token(db: Session, user: User, refresh_raw: str) -> None:
    token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_opaque_token(refresh_raw),
            RefreshToken.user_id == user.id,
        )
    )
    if token and token.revoked_at is None:
        token.revoked_at = utcnow()
        db.commit()


def revoke_all_refresh_tokens(db: Session, user: User) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def create_one_time_token(
    db: Session, user: User, purpose: TokenPurpose, expires_at: datetime
) -> str:
    now = utcnow()
    db.execute(
        update(OneTimeToken)
        .where(
            OneTimeToken.user_id == user.id,
            OneTimeToken.purpose == purpose,
            OneTimeToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw = generate_opaque_token()
    db.add(
        OneTimeToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_opaque_token(raw),
            expires_at=expires_at,
        )
    )
    return raw


def verify_email_token(db: Session, raw_token: str) -> User:
    token = db.scalar(
        select(OneTimeToken).where(
            OneTimeToken.token_hash == hash_opaque_token(raw_token),
            OneTimeToken.purpose == TokenPurpose.EMAIL_VERIFICATION,
            OneTimeToken.used_at.is_(None),
        )
    )
    if token is None:
        raise AppError(400, "invalid_token", "This verification link is invalid or has expired.")
    if as_utc(token.expires_at) <= utcnow():
        raise AppError(
            400, "expired_token", "This verification link has expired. Request a new one."
        )
    user = db.get(User, token.user_id)
    if user is None:
        raise AppError(400, "invalid_token", "This verification link is invalid or has expired.")
    token.used_at = utcnow()
    user.email_verified = True
    record_audit(
        db,
        action="auth.email_verified",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return user


def resend_verification_email(db: Session, user: User) -> None:
    if user.email_verified:
        raise AppError(400, "already_verified", "Your email address is already verified.")
    token = create_one_time_token(
        db, user, TokenPurpose.EMAIL_VERIFICATION, token_expiry("email_verification")
    )
    db.commit()
    send_verification_email(user.email, token, user.full_name)


def request_password_reset(db: Session, email: str) -> None:
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return
    token = create_one_time_token(
        db, user, TokenPurpose.PASSWORD_RESET, token_expiry("password_reset")
    )
    db.commit()
    try:
        send_password_reset_email(user.email, token, user.full_name)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to send password reset email to %s", user.email)


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    token = db.scalar(
        select(OneTimeToken).where(
            OneTimeToken.token_hash == hash_opaque_token(raw_token),
            OneTimeToken.purpose == TokenPurpose.PASSWORD_RESET,
            OneTimeToken.used_at.is_(None),
        )
    )
    if token is None:
        raise AppError(400, "invalid_token", "This reset link is invalid or has expired.")
    if as_utc(token.expires_at) <= utcnow():
        raise AppError(400, "expired_token", "This reset link has expired. Request a new one.")
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise AppError(400, "invalid_token", "This reset link is invalid or has expired.")

    token.used_at = utcnow()
    user.password_hash = hash_password(new_password)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    record_audit(
        db,
        action="auth.password_reset",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AppError(400, "invalid_current_password", "Your current password is incorrect.")
    if verify_password(new_password, user.password_hash):
        raise AppError(
            400, "password_unchanged", "The new password must differ from the current one."
        )
    user.password_hash = hash_password(new_password)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    record_audit(
        db,
        action="auth.password_changed",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
