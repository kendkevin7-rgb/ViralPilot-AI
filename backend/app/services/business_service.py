from fastapi import Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.plans import limits_for
from app.models import BusinessProfile, Organization
from app.schemas.business import BusinessProfileCreate, BusinessProfileUpdate
from app.services.audit import record_audit


def list_profiles(db: Session, organization_id: str) -> list[BusinessProfile]:
    return list(
        db.scalars(
            select(BusinessProfile)
            .where(BusinessProfile.organization_id == organization_id)
            .order_by(BusinessProfile.is_primary.desc(), BusinessProfile.created_at.asc())
        ).all()
    )


def get_profile(db: Session, organization_id: str, profile_id: str) -> BusinessProfile:
    profile = db.scalar(
        select(BusinessProfile).where(
            BusinessProfile.id == profile_id,
            BusinessProfile.organization_id == organization_id,
        )
    )
    if profile is None:
        raise AppError(404, "profile_not_found", "Business profile not found.")
    return profile


def _unset_primary(db: Session, organization_id: str, except_id: str | None = None) -> None:
    statement = (
        update(BusinessProfile)
        .where(
            BusinessProfile.organization_id == organization_id,
            BusinessProfile.is_primary.is_(True),
        )
        .values(is_primary=False)
    )
    if except_id:
        statement = statement.where(BusinessProfile.id != except_id)
    db.execute(statement)


def create_profile(
    db: Session,
    organization: Organization,
    data: BusinessProfileCreate,
    actor_user_id: str,
    request: Request | None,
) -> BusinessProfile:
    limits = limits_for(organization.plan)
    existing_count = int(
        db.scalar(
            select(func.count())
            .select_from(BusinessProfile)
            .where(BusinessProfile.organization_id == organization.id)
        )
        or 0
    )
    if existing_count >= limits.business_profiles:
        raise AppError(
            402,
            "plan_limit_reached",
            f"Your {organization.plan.value.title()} plan supports up to "
            f"{limits.business_profiles} business profile(s). Upgrade to add more.",
            {"limit": limits.business_profiles, "current": existing_count},
        )

    should_be_primary = data.is_primary or existing_count == 0
    if should_be_primary:
        _unset_primary(db, organization.id)

    profile = BusinessProfile(
        organization_id=organization.id,
        name=data.name,
        industry=data.industry,
        description=data.description,
        country=data.country,
        city=data.city,
        website=data.website,
        target_audience=data.target_audience,
        brand_tone=data.brand_tone,
        logo_url=data.logo_url,
        is_primary=should_be_primary,
    )
    db.add(profile)
    db.flush()
    record_audit(
        db,
        action="business_profile.created",
        actor_user_id=actor_user_id,
        organization_id=organization.id,
        resource_type="business_profile",
        resource_id=profile.id,
        request=request,
    )
    db.commit()
    db.refresh(profile)
    return profile


def update_profile(
    db: Session,
    profile: BusinessProfile,
    data: BusinessProfileUpdate,
    actor_user_id: str,
    request: Request | None,
) -> BusinessProfile:
    changes = data.model_dump(exclude_unset=True)
    if "is_primary" in changes:
        if changes["is_primary"]:
            _unset_primary(db, profile.organization_id, except_id=profile.id)
            profile.is_primary = True
        elif profile.is_primary:
            other_count = int(
                db.scalar(
                    select(func.count())
                    .select_from(BusinessProfile)
                    .where(
                        BusinessProfile.organization_id == profile.organization_id,
                        BusinessProfile.id != profile.id,
                    )
                )
                or 0
            )
            if other_count > 0:
                raise AppError(
                    400,
                    "primary_required",
                    "Set another profile as primary instead of unsetting the current primary "
                    "profile.",
                )
        del changes["is_primary"]

    for field_name, value in changes.items():
        setattr(profile, field_name, value)

    record_audit(
        db,
        action="business_profile.updated",
        actor_user_id=actor_user_id,
        organization_id=profile.organization_id,
        resource_type="business_profile",
        resource_id=profile.id,
        details={"fields": sorted(changes.keys())},
        request=request,
    )
    db.commit()
    db.refresh(profile)
    return profile


def delete_profile(
    db: Session,
    profile: BusinessProfile,
    actor_user_id: str,
    request: Request | None,
) -> None:
    organization_id = profile.organization_id
    was_primary = profile.is_primary
    profile_id = profile.id
    db.delete(profile)
    db.flush()

    if was_primary:
        next_profile = db.scalar(
            select(BusinessProfile)
            .where(BusinessProfile.organization_id == organization_id)
            .order_by(BusinessProfile.created_at.asc())
        )
        if next_profile is not None:
            next_profile.is_primary = True

    record_audit(
        db,
        action="business_profile.deleted",
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        resource_type="business_profile",
        resource_id=profile_id,
        request=request,
    )
    db.commit()
