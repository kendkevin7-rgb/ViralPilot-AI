from datetime import datetime

from pydantic import EmailStr, Field, field_validator

from app.models.enums import OrgRole, PlanTier
from app.schemas.common import APIModel


class OrganizationPublic(APIModel):
    id: str
    name: str
    slug: str
    description: str | None
    website: str | None
    country: str
    timezone: str
    plan: PlanTier
    role: OrgRole | None = None
    member_count: int = 0
    business_profile_count: int = 0


class OrganizationUpdate(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    website: str | None = Field(default=None, max_length=500)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    timezone: str | None = Field(default=None, max_length=80)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("Website must start with http:// or https://")
        return value


class MemberPublic(APIModel):
    id: str
    user_id: str
    full_name: str
    email: EmailStr
    role: OrgRole
    joined_at: datetime


class MemberRoleUpdate(APIModel):
    role: OrgRole


class InvitationCreate(APIModel):
    email: EmailStr
    role: OrgRole = OrgRole.ANALYST

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower().strip()


class InvitationPublic(APIModel):
    id: str
    email: EmailStr
    role: OrgRole
    expires_at: datetime
    accepted_at: datetime | None
    created_at: datetime


class InvitationCreated(InvitationPublic):
    debug_invite_url: str | None = None


class InvitationAcceptResponse(APIModel):
    organization_id: str
    organization_name: str
    role: OrgRole


class TeamOverview(APIModel):
    members: list[MemberPublic]
    invitations: list[InvitationPublic]
    member_limit: int
    plan: PlanTier


class InvitationPreview(APIModel):
    organization_name: str
    email: str
    role: OrgRole
    expires_at: datetime
    valid: bool


class InvitationTokenRequest(APIModel):
    token: str = Field(min_length=20, max_length=500)


class AuditLogPublic(APIModel):
    id: str
    action: str
    actor_user_id: str | None
    resource_type: str | None
    resource_id: str | None
    details: dict | None
    created_at: datetime
