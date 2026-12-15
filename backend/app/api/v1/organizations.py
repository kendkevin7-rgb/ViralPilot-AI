from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from app.api.deps import (
    CurrentUser,
    DbSession,
    OrgContext,
    PaginationDep,
    get_org_context,
    require_org_roles,
)
from app.core.config import get_settings
from app.core.email import frontend_link
from app.core.errors import AppError
from app.core.plans import limits_for
from app.models import AuditLog, Invitation, OrganizationMember, OrgRole
from app.schemas.common import Message, Paginated
from app.schemas.organization import (
    AuditLogPublic,
    InvitationCreate,
    InvitationCreated,
    InvitationPublic,
    MemberPublic,
    MemberRoleUpdate,
    OrganizationPublic,
    OrganizationUpdate,
    TeamOverview,
)
from app.services import organization_service
from app.services.audit import record_audit

router = APIRouter(prefix="/organizations", tags=["Organizations"])
settings = get_settings()

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
OwnerAdminCtx = Annotated[OrgContext, Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN))]


def _get_member(db, organization_id: str, member_id: str) -> OrganizationMember:
    target = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == organization_id,
        )
    )
    if target is None:
        raise AppError(404, "member_not_found", "Member not found.")
    return target


@router.get("", response_model=list[OrganizationPublic])
def list_organizations(db: DbSession, user: CurrentUser) -> list[OrganizationPublic]:
    return organization_service.list_user_organizations(db, user)


@router.get("/{organization_id}", response_model=OrganizationPublic)
def get_organization(ctx: MemberCtx, db: DbSession) -> OrganizationPublic:
    return organization_service.to_organization_public(db, ctx.organization, ctx.role)


@router.patch("/{organization_id}", response_model=OrganizationPublic)
def update_organization(
    payload: OrganizationUpdate, ctx: OwnerAdminCtx, db: DbSession, request: Request
) -> OrganizationPublic:
    changes = payload.model_dump(exclude_unset=True)
    for field_name, value in changes.items():
        setattr(ctx.organization, field_name, value)
    if changes:
        record_audit(
            db,
            action="organization.updated",
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id,
            resource_type="organization",
            resource_id=ctx.organization.id,
            details={"fields": sorted(changes.keys())},
            request=request,
        )
    db.commit()
    db.refresh(ctx.organization)
    return organization_service.to_organization_public(db, ctx.organization, ctx.role)


@router.get("/{organization_id}/members", response_model=list[MemberPublic])
def list_members(ctx: MemberCtx, db: DbSession) -> list[MemberPublic]:
    return organization_service.list_members(db, ctx.organization.id)


@router.get("/{organization_id}/team", response_model=TeamOverview)
def team_overview(ctx: MemberCtx, db: DbSession) -> TeamOverview:
    invitations: list[InvitationPublic] = []
    if ctx.role in (OrgRole.OWNER, OrgRole.ADMIN):
        invitations = [
            InvitationPublic.model_validate(invite)
            for invite in organization_service.active_invitations(db, ctx.organization.id)
        ]
    return TeamOverview(
        members=organization_service.list_members(db, ctx.organization.id),
        invitations=invitations,
        member_limit=limits_for(ctx.organization.plan).team_members,
        plan=ctx.organization.plan,
    )


@router.patch("/{organization_id}/members/{member_id}", response_model=MemberPublic)
def update_member(
    member_id: str,
    payload: MemberRoleUpdate,
    ctx: OwnerAdminCtx,
    db: DbSession,
    request: Request,
) -> MemberPublic:
    target = _get_member(db, ctx.organization.id, member_id)
    return organization_service.update_member_role(
        db, ctx.organization, ctx.member, target, payload.role, request
    )


@router.delete("/{organization_id}/members/{member_id}", response_model=Message)
def delete_member(
    member_id: str, ctx: OwnerAdminCtx, db: DbSession, request: Request
) -> Message:
    target = _get_member(db, ctx.organization.id, member_id)
    organization_service.remove_member(db, ctx.organization, ctx.member, target, request)
    return Message(message="Member removed from the organization.")


@router.get("/{organization_id}/invitations", response_model=list[InvitationPublic])
def list_invitations(ctx: OwnerAdminCtx, db: DbSession) -> list[InvitationPublic]:
    return [
        InvitationPublic.model_validate(invite)
        for invite in organization_service.active_invitations(db, ctx.organization.id)
    ]


@router.post("/{organization_id}/invitations", response_model=InvitationCreated, status_code=201)
def invite_member(
    payload: InvitationCreate, ctx: OwnerAdminCtx, db: DbSession, request: Request
) -> InvitationCreated:
    invitation, raw_token = organization_service.create_invitation(
        db, ctx.organization, ctx.member, payload, request
    )
    debug_url = None
    if settings.debug and settings.email_backend == "console":
        debug_url = frontend_link("/invite", raw_token)
    return InvitationCreated(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        created_at=invitation.created_at,
        debug_invite_url=debug_url,
    )


@router.delete("/{organization_id}/invitations/{invitation_id}", response_model=Message)
def cancel_invitation(
    invitation_id: str, ctx: OwnerAdminCtx, db: DbSession, request: Request
) -> Message:
    invitation = db.get(Invitation, invitation_id)
    if invitation is None or invitation.organization_id != ctx.organization.id:
        raise AppError(404, "invitation_not_found", "Invitation not found.")
    organization_service.cancel_invitation(db, ctx.organization, ctx.member, invitation, request)
    return Message(message="Invitation cancelled.")


@router.get("/{organization_id}/audit-logs", response_model=Paginated[AuditLogPublic])
def list_audit_logs(
    ctx: OwnerAdminCtx, db: DbSession, pagination: PaginationDep
) -> Paginated[AuditLogPublic]:
    total = (
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.organization_id == ctx.organization.id)
        )
        or 0
    )
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.organization_id == ctx.organization.id)
        .order_by(AuditLog.created_at.desc())
        .limit(pagination.limit)
        .offset(pagination.offset)
    ).all()
    return Paginated[AuditLogPublic](
        items=[AuditLogPublic.model_validate(row) for row in rows],
        total=int(total),
        limit=pagination.limit,
        offset=pagination.offset,
    )
