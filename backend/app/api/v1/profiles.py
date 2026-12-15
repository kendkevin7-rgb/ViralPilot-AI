from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.models import OrgRole
from app.schemas.business import (
    BusinessProfileCreate,
    BusinessProfilePublic,
    BusinessProfileUpdate,
)
from app.schemas.common import Message
from app.services import business_service

router = APIRouter(
    prefix="/organizations/{organization_id}/business-profiles",
    tags=["Business Profiles"],
)

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
EditorCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("", response_model=list[BusinessProfilePublic])
def list_profiles(ctx: MemberCtx, db: DbSession) -> list[BusinessProfilePublic]:
    return [
        BusinessProfilePublic.model_validate(profile)
        for profile in business_service.list_profiles(db, ctx.organization.id)
    ]


@router.post("", response_model=BusinessProfilePublic, status_code=201)
def create_profile(
    payload: BusinessProfileCreate, ctx: EditorCtx, db: DbSession, request: Request
) -> BusinessProfilePublic:
    profile = business_service.create_profile(
        db, ctx.organization, payload, ctx.user.id, request
    )
    return BusinessProfilePublic.model_validate(profile)


@router.get("/{profile_id}", response_model=BusinessProfilePublic)
def get_profile(profile_id: str, ctx: MemberCtx, db: DbSession) -> BusinessProfilePublic:
    return BusinessProfilePublic.model_validate(
        business_service.get_profile(db, ctx.organization.id, profile_id)
    )


@router.patch("/{profile_id}", response_model=BusinessProfilePublic)
def update_profile(
    profile_id: str,
    payload: BusinessProfileUpdate,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> BusinessProfilePublic:
    profile = business_service.get_profile(db, ctx.organization.id, profile_id)
    updated = business_service.update_profile(db, profile, payload, ctx.user.id, request)
    return BusinessProfilePublic.model_validate(updated)


@router.delete("/{profile_id}", response_model=Message)
def delete_profile(
    profile_id: str, ctx: EditorCtx, db: DbSession, request: Request
) -> Message:
    profile = business_service.get_profile(db, ctx.organization.id, profile_id)
    business_service.delete_profile(db, profile, ctx.user.id, request)
    return Message(message="Business profile deleted.")
