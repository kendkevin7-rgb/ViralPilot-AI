from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, OrgContext, get_org_context
from app.core.plans import limits_for
from app.schemas.business import BusinessProfilePublic
from app.schemas.dashboard import DashboardSummary, PlanLimitInfo, SetupChecklist
from app.services import ad_service
from app.services.ai import build_provider
from app.services.business_service import list_profiles
from app.services.organization_service import active_invitations, list_members

router = APIRouter(prefix="/organizations/{organization_id}", tags=["Dashboard"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard(ctx: MemberCtx, db: DbSession) -> DashboardSummary:
    profiles = list_profiles(db, ctx.organization.id)
    member_count = len(list_members(db, ctx.organization.id))
    pending_invitations = len(active_invitations(db, ctx.organization.id))
    primary = next((profile for profile in profiles if profile.is_primary), None)
    limits = limits_for(ctx.organization.plan)

    setup = SetupChecklist(
        email_verified=ctx.user.email_verified,
        business_profile_created=bool(profiles),
        primary_profile_set=primary is not None,
        team_invited=member_count > 1 or pending_invitations > 0,
    )

    return DashboardSummary(
        organization_id=ctx.organization.id,
        organization_name=ctx.organization.name,
        organization_slug=ctx.organization.slug,
        plan=ctx.organization.plan,
        role=ctx.role,
        member_count=member_count,
        business_profile_count=len(profiles),
        active_invitation_count=pending_invitations,
        limits=PlanLimitInfo(
            business_profiles=limits.business_profiles,
            team_members=limits.team_members,
            social_accounts=limits.social_accounts,
            ai_generations_per_month=limits.ai_generations_per_month,
        ),
        setup=setup,
        ai_usage=ad_service.usage_snapshot(db, ctx.organization, build_provider()),
        primary_profile=BusinessProfilePublic.model_validate(primary) if primary else None,
        profiles=[BusinessProfilePublic.model_validate(profile) for profile in profiles],
    )
