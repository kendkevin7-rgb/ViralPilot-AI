from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.core.plans import require_feature
from app.models import AdPlatform, OrgRole
from app.schemas.analytics import (
    AnalyticsIngestResult,
    AnalyticsOverview,
    AudienceActivityResponse,
    BestTimesResponse,
    PostPerformanceList,
)
from app.services import analytics_service
from app.services.audit import record_audit

router = APIRouter(prefix="/organizations/{organization_id}/analytics", tags=["Analytics"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("/overview", response_model=AnalyticsOverview)
def analytics_overview(
    ctx: MemberCtx,
    db: DbSession,
    days: Annotated[int, Query(ge=7, le=90)] = 30,
    platform: AdPlatform | None = None,
) -> AnalyticsOverview:
    require_feature(ctx.organization.plan, "advanced_analytics")
    return analytics_service.overview(db, ctx.organization, days=days, platform=platform)


@router.get("/posts", response_model=PostPerformanceList)
def analytics_posts(
    ctx: MemberCtx,
    db: DbSession,
    days: Annotated[int, Query(ge=7, le=90)] = 30,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    order: Annotated[str, Query(pattern="^(top|bottom)$")] = "top",
) -> PostPerformanceList:
    require_feature(ctx.organization.plan, "advanced_analytics")
    return analytics_service.posts(
        db, ctx.organization, days=days, limit=limit, order=order
    )


@router.get("/best-times", response_model=BestTimesResponse)
def analytics_best_times(
    ctx: MemberCtx,
    db: DbSession,
    days: Annotated[int, Query(ge=7, le=180)] = 90,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> BestTimesResponse:
    require_feature(ctx.organization.plan, "advanced_analytics")
    return analytics_service.best_times(db, ctx.organization, days=days, limit=limit)


@router.get("/audience", response_model=AudienceActivityResponse)
def analytics_audience(
    ctx: MemberCtx,
    db: DbSession,
    platform: AdPlatform | None = None,
) -> AudienceActivityResponse:
    require_feature(ctx.organization.plan, "advanced_analytics")
    return analytics_service.audience(db, ctx.organization, platform=platform)


@router.post("/ingest", response_model=AnalyticsIngestResult)
def analytics_ingest(
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
    days: Annotated[int, Query(ge=7, le=90)] | None = None,
) -> AnalyticsIngestResult:
    require_feature(ctx.organization.plan, "advanced_analytics")
    result = analytics_service.ingest(db, ctx.organization, days=days)
    record_audit(
        db,
        action="analytics.ingested",
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id,
        resource_type="organization",
        resource_id=ctx.organization.id,
        details={
            "accounts": result.accounts_processed,
            "posts": result.posts_processed,
            "provider": result.provider_name,
        },
        request=request,
        commit=True,
    )
    return result


@router.get("/report.csv")
def analytics_report(
    ctx: MemberCtx,
    db: DbSession,
    days: Annotated[int, Query(ge=7, le=90)] = 30,
) -> Response:
    require_feature(ctx.organization.plan, "advanced_analytics")
    require_feature(ctx.organization.plan, "report_export")
    content = analytics_service.report_csv(db, ctx.organization, days=days)
    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="viralpilot-analytics-{ctx.organization.slug}.csv"'
            )
        },
    )
