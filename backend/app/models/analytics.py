from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utcnow
from app.models.base import Base, UUIDPrimaryKeyMixin
from app.models.enums import AdPlatform, MetricKind


class AnalyticsSnapshot(UUIDPrimaryKeyMixin, Base):
    """One row per connected account per day.

    Nullable metric columns mean "not available from this platform", never zero.
    """

    __tablename__ = "analytics_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "social_account_id",
            "snapshot_date",
            name="uq_analytics_snapshot_account_day",
        ),
        Index("ix_analytics_snapshots_org_date", "organization_id", "snapshot_date"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False, index=True
    )
    social_account_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audience_gained: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reach: Mapped[int | None] = mapped_column(Integer, nullable=True)
    impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    likes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comments: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shares: Mapped[int | None] = mapped_column(Integer, nullable=True)
    saves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    conversions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engagements: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    is_mock: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class EngagementMetric(UUIDPrimaryKeyMixin, Base):
    """Per-published-post metric point. Unavailable metrics are simply absent."""

    __tablename__ = "engagement_metrics"
    __table_args__ = (
        Index("ix_engagement_metrics_job_date", "publishing_job_id", "captured_for_date"),
        Index("ix_engagement_metrics_org_date", "organization_id", "captured_for_date"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False
    )
    social_account_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("social_accounts.id", ondelete="SET NULL"), nullable=True
    )
    publishing_job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("publishing_jobs.id", ondelete="CASCADE"), nullable=True
    )
    metric: Mapped[MetricKind] = mapped_column(
        Enum(MetricKind, native_enum=False, length=32), nullable=False
    )
    value: Mapped[int] = mapped_column(Integer, nullable=False)
    captured_for_date: Mapped[date] = mapped_column(Date, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    is_mock: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AudienceInsight(UUIDPrimaryKeyMixin, Base):
    """Audience activity grid per platform, weekday (0=Monday) and hour."""

    __tablename__ = "audience_insights"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "day_of_week",
            "hour",
            name="uq_audience_insight_slot",
        ),
        Index("ix_audience_insights_org_platform", "organization_id", "platform"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    hour: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="mock", nullable=False)
    is_mock: Mapped[bool] = mapped_column(default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


__all__ = ["AnalyticsSnapshot", "AudienceInsight", "EngagementMetric"]
