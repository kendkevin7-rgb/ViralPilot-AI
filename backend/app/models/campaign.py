from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import CampaignObjective, CampaignStatus


class Campaign(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "campaigns"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    objective: Mapped[CampaignObjective] = mapped_column(
        Enum(CampaignObjective, native_enum=False, length=32), nullable=False
    )
    status: Mapped[CampaignStatus] = mapped_column(
        Enum(CampaignStatus, native_enum=False, length=32),
        default=CampaignStatus.DRAFT,
        nullable=False,
        index=True,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    target_audience: Mapped[str] = mapped_column(String(300), nullable=False)
    product_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    budget_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    posts: Mapped[list["CampaignPost"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignPost(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "campaign_posts"
    __table_args__ = (
        UniqueConstraint("campaign_id", "publishing_job_id", name="uq_campaign_post_job"),
    )

    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    publishing_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("publishing_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    campaign: Mapped["Campaign"] = relationship(back_populates="posts")


__all__ = ["Campaign", "CampaignPost"]
