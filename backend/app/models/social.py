from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    AdPlatform,
    PublishingAttemptStatus,
    PublishingStatus,
    SocialAccountStatus,
)


class SocialAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "social_accounts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_account_id",
            name="uq_social_account_external",
        ),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False
    )
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[SocialAccountStatus] = mapped_column(
        Enum(SocialAccountStatus, native_enum=False, length=32),
        default=SocialAccountStatus.CONNECTED,
        nullable=False,
        index=True,
    )
    is_mock: Mapped[bool] = mapped_column(default=False, nullable=False)
    connected_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_health_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    credential: Mapped["OAuthCredential | None"] = relationship(
        back_populates="account", cascade="all, delete-orphan", uselist=False
    )


class OAuthCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "oauth_credentials"

    social_account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("social_accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(40), default="Bearer", nullable=False)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_refreshed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    account: Mapped[SocialAccount] = relationship(back_populates="credential")


class PublishingJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "publishing_jobs"
    __table_args__ = (
        Index("ix_publishing_jobs_org_scheduled", "organization_id", "scheduled_for"),
        Index("ix_publishing_jobs_status_scheduled", "status", "scheduled_for"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    social_account_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("social_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ad_project_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ad_projects.id", ondelete="SET NULL"), nullable=True
    )
    ad_variant_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ad_variants.id", ondelete="SET NULL"), nullable=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False
    )
    headline: Mapped[str] = mapped_column(String(300), nullable=False)
    caption: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cta: Mapped[str] = mapped_column(String(200), nullable=False)
    hashtags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    script: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    timezone: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[PublishingStatus] = mapped_column(
        Enum(PublishingStatus, native_enum=False, length=32),
        default=PublishingStatus.SCHEDULED,
        nullable=False,
        index=True,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    external_post_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    social_account: Mapped[SocialAccount] = relationship()
    attempts: Mapped[list["PublishingAttempt"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="PublishingAttempt.attempt_number",
    )


class PublishingAttempt(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "publishing_attempts"
    __table_args__ = (
        UniqueConstraint("job_id", "attempt_number", name="uq_publishing_attempt_number"),
    )

    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("publishing_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[PublishingAttemptStatus] = mapped_column(
        Enum(PublishingAttemptStatus, native_enum=False, length=16), nullable=False
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped[PublishingJob] = relationship(back_populates="attempts")


__all__ = ["OAuthCredential", "PublishingAttempt", "PublishingJob", "SocialAccount"]
