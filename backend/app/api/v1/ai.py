from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, OrgContext, get_org_context
from app.schemas.ad import AIProviderPublic, AIUsagePublic
from app.services import ad_service
from app.services.ai import build_provider

router = APIRouter(prefix="/organizations/{organization_id}/ai", tags=["AI Ad Studio"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]


@router.get("/usage", response_model=AIUsagePublic)
def get_usage(ctx: MemberCtx, db: DbSession) -> AIUsagePublic:
    return ad_service.usage_snapshot(db, ctx.organization, build_provider())


@router.get("/provider", response_model=AIProviderPublic)
def get_provider(_ctx: MemberCtx) -> AIProviderPublic:
    return ad_service.provider_status()


__all__ = ["router"]
