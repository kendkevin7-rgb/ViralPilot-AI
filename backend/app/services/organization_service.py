import logging

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import send_invitation_email
from app.core.errors import AppError
from app.core.plans import limits_for
from app.core.security import (
    as_utc,
    generate_opaque_token,
    hash_opaque_token,
    token_expiry,
    utcnow,
)
from app.models import (
    BusinessProfile,
    Invitation,
    Organization,
    OrganizationMember,
    OrgRole,
    User,
)
from app.schemas.organization import InvitationCreate, MemberPublic, OrganizationPublic
from app.services.audit import record_audit

logger = logging.getLogger("viralpilot.organizations")
settings = get_settings()

OWNER_MANAGED_ROLES = {
    OrgRole.ADMIN,
    OrgRole.MARKETING_MANAGER,
    OrgRole.CONTENT_CREATOR,
    OrgRole.ANALYST,
}
ADMIN_MANAGED_ROLES = {OrgRole.MARKETING_MANAGER, OrgRole.CONTENT_CREATOR, OrgRole.ANALYST}
INVITABLE_BY_OWNER = OWNER_MANAGED_ROLES
INVITABLE_BY_ADMIN = ADMIN_MANAGED_ROLES


def organization_counts(db: Session, organization_id: str) -> tuple[int, int]:
    member_count = db.scalar(
        select(func.count())
        .select_from(OrganizationMember)
        .where(OrganizationMember.organization_id == organization_id)
    )
    profile_count = db.scalar(
        select(func.count())
        .select_from(BusinessProfile)
        .where(BusinessProfile.organization_id == organization_id)
    )
    return int(member_count or 0), int(profile_count or 0)


def to_organization_public(
    db: Session, organization: Organization, role: OrgRole | None = None
) -> OrganizationPublic:
    member_count, profile_count = organization_counts(db, organization.id)
    return OrganizationPublic(
        id=organization.id,
        name=organization.name,
        slug=organization.slug,
        description=organization.description,
        website=organization.website,
        country=organization.country,
        timezone=organization.timezone,
        plan=organization.plan,
        role=role,
        member_count=member_count,
        business_profile_count=profile_count,
    )


def list_user_organizations(db: Session, user: User) -> list[OrganizationPublic]:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user.id)
        .order_by(Organization.created_at.asc())
    ).all()
    return [to_organization_public(db, org, role) for org, role in rows]


def list_members(db: Session, organization_id: str) -> list[MemberPublic]:
    rows = db.execute(
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == organization_id)
        .order_by(OrganizationMember.joined_at.asc())
    ).all()
    return [
        MemberPublic(
            id=membership.id,
            user_id=member_user.id,
            full_name=member_user.full_name,
            email=member_user.email,
            role=membership.role,
            joined_at=membership.joined_at,
        )
        for membership, member_user in rows
    ]


def active_invitations(db: Session, organization_id: str) -> list[Invitation]:
    now = utcnow()
    rows = db.scalars(
        select(Invitation)
        .where(
            Invitation.organization_id == organization_id,
            Invitation.accepted_at.is_(None),
        )
        .order_by(Invitation.created_at.desc())
    ).all()
    return [invitation for invitation in rows if as_utc(invitation.expires_at) > now]


def owner_count(db: Session, organization_id: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(OrganizationMember)
            .where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == OrgRole.OWNER,
            )
        )
        or 0
    )


def ensure_can_manage_member(actor_role: OrgRole, target_role: OrgRole) -> None:
    if target_role == OrgRole.OWNER:
        raise AppError(
            403, "owner_protected", "Ownership changes require a dedicated ownership transfer."
        )
    if actor_role == OrgRole.OWNER:
        return
    if actor_role == OrgRole.ADMIN and target_role in ADMIN_MANAGED_ROLES:
        return
    raise AppError(403, "forbidden", "You cannot manage a member with this role.")


def update_member_role(
    db: Session,
    organization: Organization,
    actor_membership: OrganizationMember,
    target: OrganizationMember,
    new_role: OrgRole,
    request: Request | None,
) -> MemberPublic:
    if target.user_id == actor_membership.user_id:
        raise AppError(400, "cannot_change_own_role", "You cannot change your own role.")
    ensure_can_manage_member(actor_membership.role, target.role)
    if new_role == OrgRole.OWNER:
        raise AppError(400, "invalid_role", "Use ownership transfer to assign the owner role.")
    if actor_membership.role == OrgRole.ADMIN and new_role not in ADMIN_MANAGED_ROLES:
        raise AppError(403, "forbidden", "You cannot assign this role.")

    previous_role = target.role
    target.role = new_role
    member_user = db.get(User, target.user_id)
    record_audit(
        db,
        action="member.role_changed",
        actor_user_id=actor_membership.user_id,
        organization_id=organization.id,
        resource_type="organization_member",
        resource_id=target.id,
        details={"from": previous_role.value, "to": new_role.value},
        request=request,
    )
    db.commit()
    assert member_user is not None
    return MemberPublic(
        id=target.id,
        user_id=member_user.id,
        full_name=member_user.full_name,
        email=member_user.email,
        role=target.role,
        joined_at=target.joined_at,
    )


def remove_member(
    db: Session,
    organization: Organization,
    actor_membership: OrganizationMember,
    target: OrganizationMember,
    request: Request | None,
) -> None:
    is_self = target.user_id == actor_membership.user_id
    if not is_self:
        ensure_can_manage_member(actor_membership.role, target.role)
    if target.role == OrgRole.OWNER and owner_count(db, organization.id) <= 1:
        raise AppError(
            409,
            "last_owner",
            "The organization must keep at least one owner. Transfer ownership first.",
        )
    member_user = db.get(User, target.user_id)
    db.delete(target)
    record_audit(
        db,
        action="member.removed",
        actor_user_id=actor_membership.user_id,
        organization_id=organization.id,
        resource_type="organization_member",
        resource_id=target.id,
        details={"user_email": member_user.email if member_user else None, "self": is_self},
        request=request,
    )
    db.commit()


def create_invitation(
    db: Session,
    organization: Organization,
    actor_membership: OrganizationMember,
    data: InvitationCreate,
    request: Request | None,
) -> tuple[Invitation, str]:
    invitable = (
        INVITABLE_BY_OWNER if actor_membership.role == OrgRole.OWNER else INVITABLE_BY_ADMIN
    )
    if actor_membership.role not in (OrgRole.OWNER, OrgRole.ADMIN):
        raise AppError(403, "forbidden", "Only owners and administrators can invite members.")
    if data.role not in invitable:
        raise AppError(403, "forbidden", "You cannot invite a member with this role.")

    existing_member = db.execute(
        select(OrganizationMember)
        .join(User, User.id == OrganizationMember.user_id)
        .where(
            OrganizationMember.organization_id == organization.id,
            User.email == str(data.email).lower(),
        )
    ).scalar_one_or_none()
    if existing_member is not None:
        raise AppError(
            409, "already_member", "This person is already a member of the organization."
        )

    limits = limits_for(organization.plan)
    member_count = int(
        db.scalar(
            select(func.count())
            .select_from(OrganizationMember)
            .where(OrganizationMember.organization_id == organization.id)
        )
        or 0
    )
    pending = active_invitations(db, organization.id)
    if member_count + len(pending) >= limits.team_members:
        raise AppError(
            402,
            "plan_limit_reached",
            f"Your {organization.plan.value.title()} plan supports up to "
            f"{limits.team_members} team members. Upgrade your plan to invite more people.",
            {"limit": limits.team_members, "current": member_count + len(pending)},
        )

    raw_token = generate_opaque_token()
    token_hash = hash_opaque_token(raw_token)
    expires_at = token_expiry("invitation")

    existing_invite = next(
        (invite for invite in pending if invite.email.lower() == str(data.email).lower()), None
    )
    if existing_invite is not None:
        existing_invite.role = data.role
        existing_invite.token_hash = token_hash
        existing_invite.expires_at = expires_at
        existing_invite.invited_by_id = actor_membership.user_id
        invitation = existing_invite
    else:
        invitation = Invitation(
            organization_id=organization.id,
            email=str(data.email).lower(),
            role=data.role,
            token_hash=token_hash,
            invited_by_id=actor_membership.user_id,
            expires_at=expires_at,
        )
        db.add(invitation)

    actor = db.get(User, actor_membership.user_id)
    record_audit(
        db,
        action="invitation.created",
        actor_user_id=actor_membership.user_id,
        organization_id=organization.id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"email": str(data.email).lower(), "role": data.role.value},
        request=request,
    )
    db.commit()

    try:
        send_invitation_email(
            str(data.email),
            raw_token,
            organization.name,
            actor.full_name if actor else "A teammate",
            data.role.value.replace("_", " ").title(),
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to send invitation email to %s", data.email)
    return invitation, raw_token


def cancel_invitation(
    db: Session,
    organization: Organization,
    actor_membership: OrganizationMember,
    invitation: Invitation,
    request: Request | None,
) -> None:
    if actor_membership.role not in (OrgRole.OWNER, OrgRole.ADMIN):
        raise AppError(403, "forbidden", "Only owners and administrators can cancel invitations.")
    if invitation.organization_id != organization.id:
        raise AppError(404, "invitation_not_found", "Invitation not found.")
    if invitation.accepted_at is not None:
        raise AppError(409, "invitation_accepted", "This invitation was already accepted.")
    db.delete(invitation)
    record_audit(
        db,
        action="invitation.cancelled",
        actor_user_id=actor_membership.user_id,
        organization_id=organization.id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"email": invitation.email},
        request=request,
    )
    db.commit()


def accept_invitation(
    db: Session, user: User, raw_token: str, request: Request | None
) -> tuple[Organization, OrgRole]:
    invitation = db.scalar(
        select(Invitation).where(Invitation.token_hash == hash_opaque_token(raw_token))
    )
    if invitation is None:
        raise AppError(404, "invitation_not_found", "This invitation link is invalid.")
    if invitation.accepted_at is not None:
        raise AppError(409, "invitation_used", "This invitation has already been used.")
    if as_utc(invitation.expires_at) <= utcnow():
        raise AppError(400, "invitation_expired", "This invitation has expired. Ask for a new one.")
    if invitation.email.lower() != user.email.lower():
        raise AppError(
            403,
            "invitation_email_mismatch",
            "This invitation was sent to a different email address. Sign in with that address.",
        )

    organization = db.get(Organization, invitation.organization_id)
    if organization is None:
        raise AppError(404, "organization_not_found", "The organization no longer exists.")

    existing = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if existing is not None:
        invitation.accepted_at = utcnow()
        db.commit()
        return organization, existing.role

    limits = limits_for(organization.plan)
    member_count = int(
        db.scalar(
            select(func.count())
            .select_from(OrganizationMember)
            .where(OrganizationMember.organization_id == organization.id)
        )
        or 0
    )
    if member_count >= limits.team_members:
        raise AppError(
            402,
            "plan_limit_reached",
            "This organization has reached its team member limit for the current plan.",
            {"limit": limits.team_members},
        )

    membership = OrganizationMember(
        organization_id=organization.id,
        user_id=user.id,
        role=invitation.role,
        invited_by_id=invitation.invited_by_id,
    )
    db.add(membership)
    invitation.accepted_at = utcnow()
    record_audit(
        db,
        action="invitation.accepted",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"role": invitation.role.value},
        request=request,
    )
    db.commit()
    return organization, invitation.role


__all__ = [
    "accept_invitation",
    "active_invitations",
    "cancel_invitation",
    "create_invitation",
    "list_members",
    "list_user_organizations",
    "organization_counts",
    "remove_member",
    "to_organization_public",
    "update_member_role",
]
