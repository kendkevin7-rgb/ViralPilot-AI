from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import AdPlatform, TrendCategory, TrendDirection


class TrendRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "trend_records"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "category",
            "name",
            name="uq_trend_record_identity",
        ),
        Index("ix_trend_records_org_score", "organization_id", "score"),
        Index("ix_trend_records_org_last_seen", "organization_id", "last_seen_at"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[AdPlatform] = mapped_column(
        Enum(AdPlatform, native_enum=False, length=32), nullable=False, index=True
    )
    category: Mapped[TrendCategory] = mapped_column(
        Enum(TrendCategory, native_enum=False, length=32), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str] = mapped_column(String(2), default="RW", nullable=False)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    direction: Mapped[TrendDirection] = mapped_column(
        Enum(TrendDirection, native_enum=False, length=16),
        default=TrendDirection.STEADY,
        nullable=False,
        index=True,
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    growth_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    engagement_signal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    search_interest: Mapped[float | None] = mapped_column(Float, nullable=True)
    consistency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    relevance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    age_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source: Mapped[str] = mapped_column(String(80), default="mock", nullable=False)
    is_mock: Mapped[bool] = mapped_column(default=True, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    observations: Mapped[list["TrendObservation"]] = relationship(
        back_populates="trend", cascade="all, delete-orphan"
    )


class TrendObservation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "trend_observations"
    __table_args__ = (Index("ix_trend_observations_trend_time", "trend_id", "observed_at"),)

    trend_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trend_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    growth_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    engagement_signal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    search_interest: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    trend: Mapped["TrendRecord"] = relationship(back_populates="observations")


__all__ = ["TrendObservation", "TrendRecord"]
