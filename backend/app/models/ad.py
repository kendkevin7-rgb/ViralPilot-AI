from datetime import datetime

from sqlalchemy import (
    JSON,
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
from app.models.enums import AdAssetKind, AdObjective, AdPlatform, AdStatus


class AdProject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ad_projects"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[str | None] = mapped_column(String(50), nullable=True)
    promotion: Mapped[str | None] = mapped_column(String(300), nullable=True)
    target_audience: Mapped[str] = mapped_column(String(300), nullable=False)
    objective: Mapped[AdObjective] = mapped_column(
        Enum(AdObjective, native_enum=False, length=32), nullable=False
    )
    tone: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[AdStatus] = mapped_column(
        Enum(AdStatus, native_enum=False, length=32), default=AdStatus.DRAFT, nullable=False
    )

    organization: Mapped["Organization"] = relationship()  # noqa: F821
    variants: Mapped[list["AdVariant"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="AdVariant.platform"
    )
    assets: Mapped[list["AdAsset"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="AdAsset.created_at"
    )


class AdVariant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ad_variants"
    __table_args__ = (UniqueConstraint("project_id", "platform", name="uq_ad_variant_platform"),)

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ad_projects.id", ondelete="CASCADE"), nullable=False, index=True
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
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    generation: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_edited: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_approved: Mapped[bool] = mapped_column(default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    project: Mapped["AdProject"] = relationship(back_populates="variants")


class AdAsset(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ad_assets"

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ad_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[AdAssetKind] = mapped_column(
        Enum(AdAssetKind, native_enum=False, length=16), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    project: Mapped["AdProject"] = relationship(back_populates="assets")


class AIUsageEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_usage_events"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ad_projects.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


__all__: list[str] = [
    "AIUsageEvent",
    "AdAsset",
    "AdProject",
    "AdVariant",
]
