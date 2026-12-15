from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.models import CampaignStatus, OrgRole
from app.schemas.campaign import (
    CampaignCreate,
    CampaignDetail,
    CampaignPostAttach,
    CampaignPublic,
    CampaignUpdate,
)
from app.schemas.common import Message
from app.services import campaign_service

router = APIRouter(prefix="/organizations/{organization_id}/campaigns", tags=["Campaigns"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("", response_model=list[CampaignPublic])
def list_campaigns(
    ctx: MemberCtx,
    db: DbSession,
    campaign_status: Annotated[CampaignStatus | None, Query(alias="status")] = None,
    q: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[CampaignPublic]:
    return campaign_service.list_campaigns(
        db, ctx.organization, status=campaign_status, query=q, limit=limit
    )


@router.post("", response_model=CampaignPublic, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate, ctx: ManagerCtx, db: DbSession, request: Request
) -> CampaignPublic:
    return campaign_service.create(db, ctx.organization, ctx.user, payload, request)


@router.get("/{campaign_id}", response_model=CampaignDetail)
def campaign_detail(campaign_id: str, ctx: MemberCtx, db: DbSession) -> CampaignDetail:
    return campaign_service.detail(db, ctx.organization, campaign_id)


@router.patch("/{campaign_id}", response_model=CampaignPublic)
def update_campaign(
    campaign_id: str,
    payload: CampaignUpdate,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> CampaignPublic:
    return campaign_service.update(
        db, ctx.organization, ctx.user, campaign_id, payload, request
    )


@router.delete("/{campaign_id}", response_model=Message)
def delete_campaign(
    campaign_id: str, ctx: ManagerCtx, db: DbSession, request: Request
) -> Message:
    campaign_service.remove(db, ctx.organization, ctx.user, campaign_id, request)
    return Message(message="Campaign deleted.")


@router.post("/{campaign_id}/posts", response_model=CampaignDetail)
def attach_campaign_post(
    campaign_id: str,
    payload: CampaignPostAttach,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> CampaignDetail:
    return campaign_service.attach_post(
        db,
        ctx.organization,
        ctx.user,
        campaign_id,
        payload.publishing_job_id,
        request,
    )


@router.delete("/{campaign_id}/posts/{publishing_job_id}", response_model=CampaignDetail)
def detach_campaign_post(
    campaign_id: str,
    publishing_job_id: str,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> CampaignDetail:
    return campaign_service.detach_post(
        db, ctx.organization, ctx.user, campaign_id, publishing_job_id, request
    )
