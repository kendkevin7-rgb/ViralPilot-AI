from pydantic import BaseModel

from app.models.enums import OrgRole, PlanTier
from app.schemas.ad import AIUsagePublic
from app.schemas.business import BusinessProfilePublic


class PlanLimitInfo(BaseModel):
    business_profiles: int
    team_members: int
    social_accounts: int
    ai_generations_per_month: int


class SetupChecklist(BaseModel):
    email_verified: bool
    business_profile_created: bool
    primary_profile_set: bool
    team_invited: bool


class DashboardSummary(BaseModel):
    organization_id: str
    organization_name: str
    organization_slug: str
    plan: PlanTier
    role: OrgRole
    member_count: int
    business_profile_count: int
    active_invitation_count: int
    limits: PlanLimitInfo
    setup: SetupChecklist
    ai_usage: AIUsagePublic
    primary_profile: BusinessProfilePublic | None
    profiles: list[BusinessProfilePublic]
