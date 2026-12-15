from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.core.plans import require_feature
from app.models import AdPlatform, OrgRole, TrendCategory, TrendDirection
from app.schemas.trends import (
    TrendDetail,
    TrendOverview,
    TrendRecommendationsResponse,
    TrendRefreshRequest,
)
from app.services import trend_service

router = APIRouter(prefix="/organizations/{organization_id}/trends", tags=["Trends"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("", response_model=TrendOverview)
def list_trends(
    ctx: MemberCtx,
    db: DbSession,
    platform: AdPlatform | None = None,
    category: TrendCategory | None = None,
    direction: TrendDirection | None = None,
    country: str | None = None,
    q: str | None = None,
    start: Annotated[datetime | None, Query()] = None,
    end: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> TrendOverview:
    require_feature(ctx.organization.plan, "trend_intelligence")
    return trend_service.list_trends(
        db,
        ctx.organization,
        platform=platform,
        category=category,
        direction=direction,
        country=country,
        query=q,
        start=start,
        end=end,
        limit=limit,
    )


@router.get("/recommendations", response_model=TrendRecommendationsResponse)
def recommendations(
    ctx: MemberCtx,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
) -> TrendRecommendationsResponse:
    require_feature(ctx.organization.plan, "trend_intelligence")
    return trend_service.recommendations(db, ctx.organization, limit=limit)


@router.post("/refresh", response_model=TrendOverview)
def refresh(
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
    payload: TrendRefreshRequest | None = None,
) -> TrendOverview:
    require_feature(ctx.organization.plan, "trend_intelligence")
    return trend_service.refresh_trends(
        db,
        ctx.organization,
        ctx.user,
        platforms=payload.platforms if payload else None,
        request=request,
    )


@router.get("/{trend_id}", response_model=TrendDetail)
def get_trend(trend_id: str, ctx: MemberCtx, db: DbSession) -> TrendDetail:
    require_feature(ctx.organization.plan, "trend_intelligence")
    return trend_service.trend_detail(db, ctx.organization.id, trend_id)


__all__ = ["router"]
