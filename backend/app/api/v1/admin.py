from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select

from app.api.deps import DbSession, PaginationDep, require_super_admin
from app.core.errors import AppError
from app.models import BusinessProfile, Organization, OrganizationMember, User
from app.schemas.admin import (
    AdminOrganizationRow,
    AdminStats,
    AdminUserRow,
    AdminUserStatusUpdate,
)
from app.schemas.common import Paginated
from app.services.audit import record_audit

router = APIRouter(prefix="/admin", tags=["Administration"])
SuperAdmin = Annotated[User, Depends(require_super_admin)]


@router.get("/stats", response_model=AdminStats)
def stats(_admin: SuperAdmin, db: DbSession) -> AdminStats:
    return AdminStats(
        total_users=int(db.scalar(select(func.count()).select_from(User)) or 0),
        active_users=int(
            db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0
        ),
        total_organizations=int(db.scalar(select(func.count()).select_from(Organization)) or 0),
        total_business_profiles=int(
            db.scalar(select(func.count()).select_from(BusinessProfile)) or 0
        ),
        total_members=int(db.scalar(select(func.count()).select_from(OrganizationMember)) or 0),
    )


@router.get("/organizations", response_model=Paginated[AdminOrganizationRow])
def list_organizations(
    _admin: SuperAdmin, db: DbSession, pagination: PaginationDep, search: str | None = None
) -> Paginated[AdminOrganizationRow]:
    member_count = (
        select(func.count())
        .select_from(OrganizationMember)
        .where(OrganizationMember.organization_id == Organization.id)
        .correlate(Organization)
        .scalar_subquery()
    )
    profile_count = (
        select(func.count())
        .select_from(BusinessProfile)
        .where(BusinessProfile.organization_id == Organization.id)
        .correlate(Organization)
        .scalar_subquery()
    )
    base = select(Organization, member_count, profile_count)
    count_base = select(func.count()).select_from(Organization)
    if search:
        pattern = f"%{search.strip()}%"
        filter_expr = or_(Organization.name.ilike(pattern), Organization.slug.ilike(pattern))
        base = base.where(filter_expr)
        count_base = count_base.where(filter_expr)

    total = int(db.scalar(count_base) or 0)
    rows = db.execute(
        base.order_by(Organization.created_at.desc())
        .limit(pagination.limit)
        .offset(pagination.offset)
    ).all()
    items = [
        AdminOrganizationRow(
            id=organization.id,
            name=organization.name,
            slug=organization.slug,
            plan=organization.plan,
            country=organization.country,
            member_count=int(member_total or 0),
            business_profile_count=int(profile_total or 0),
            created_at=organization.created_at,
        )
        for organization, member_total, profile_total in rows
    ]
    return Paginated[AdminOrganizationRow](
        items=items, total=total, limit=pagination.limit, offset=pagination.offset
    )


@router.get("/users", response_model=Paginated[AdminUserRow])
def list_users(
    _admin: SuperAdmin, db: DbSession, pagination: PaginationDep, search: str | None = None
) -> Paginated[AdminUserRow]:
    base = select(User)
    count_base = select(func.count()).select_from(User)
    if search:
        pattern = f"%{search.strip()}%"
        filter_expr = or_(User.email.ilike(pattern), User.full_name.ilike(pattern))
        base = base.where(filter_expr)
        count_base = count_base.where(filter_expr)
    total = int(db.scalar(count_base) or 0)
    users = db.scalars(
        base.order_by(User.created_at.desc()).limit(pagination.limit).offset(pagination.offset)
    ).all()
    return Paginated[AdminUserRow](
        items=[AdminUserRow.model_validate(user) for user in users],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.patch("/users/{user_id}/status", response_model=AdminUserRow)
def update_user_status(
    user_id: str, payload: AdminUserStatusUpdate, admin: SuperAdmin, db: DbSession
) -> AdminUserRow:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "user_not_found", "User not found.")
    if user.id == admin.id and not payload.is_active:
        raise AppError(
            400, "cannot_disable_self", "You cannot disable your own administrator account."
        )
    user.is_active = payload.is_active
    record_audit(
        db,
        action="admin.user_status_changed",
        actor_user_id=admin.id,
        resource_type="user",
        resource_id=user.id,
        details={"is_active": payload.is_active},
    )
    db.commit()
    db.refresh(user)
    return AdminUserRow.model_validate(user)
