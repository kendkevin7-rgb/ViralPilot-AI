from datetime import datetime

from pydantic import EmailStr

from app.models.enums import PlanTier
from app.schemas.common import APIModel


class AdminStats(APIModel):
    total_users: int
    active_users: int
    total_organizations: int
    total_business_profiles: int
    total_members: int


class AdminOrganizationRow(APIModel):
    id: str
    name: str
    slug: str
    plan: PlanTier
    country: str
    member_count: int
    business_profile_count: int
    created_at: datetime


class AdminUserRow(APIModel):
    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    email_verified: bool
    platform_role: str
    created_at: datetime


class AdminUserStatusUpdate(APIModel):
    is_active: bool


__all__ = ["AdminStats", "AdminOrganizationRow", "AdminUserRow", "AdminUserStatusUpdate"]
