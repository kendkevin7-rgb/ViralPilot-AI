from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.errors import AppError
from app.core.security import as_utc, hash_opaque_token, utcnow
from app.models import Invitation
from app.schemas.organization import (
    InvitationAcceptResponse,
    InvitationPreview,
    InvitationTokenRequest,
)
from app.services import organization_service

router = APIRouter(prefix="/invitations", tags=["Invitations"])


@router.get("/preview", response_model=InvitationPreview)
def preview_invitation(token: str, db: DbSession) -> InvitationPreview:
    invitation = db.scalar(
        select(Invitation).where(Invitation.token_hash == hash_opaque_token(token))
    )
    if invitation is None:
        raise AppError(404, "invitation_not_found", "This invitation link is invalid.")
    organization = invitation.organization
    is_valid = invitation.accepted_at is None and as_utc(invitation.expires_at) > utcnow()
    return InvitationPreview(
        organization_name=organization.name if organization else "Unknown organization",
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        valid=is_valid,
    )


@router.post("/accept", response_model=InvitationAcceptResponse)
def accept(
    payload: InvitationTokenRequest, db: DbSession, user: CurrentUser
) -> InvitationAcceptResponse:
    organization, role = organization_service.accept_invitation(db, user, payload.token, None)
    return InvitationAcceptResponse(
        organization_id=organization.id,
        organization_name=organization.name,
        role=role,
    )
