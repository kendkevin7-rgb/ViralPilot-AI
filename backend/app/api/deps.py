from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import TokenDecodeError, decode_access_token
from app.models import Organization, OrganizationMember, OrgRole, PlatformRole, User

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None or not credentials.credentials:
        raise AppError(401, "not_authenticated", "Authentication is required.")
    try:
        payload = decode_access_token(credentials.credentials)
    except TokenDecodeError as exc:
        raise AppError(401, "invalid_token", "Your session is invalid or has expired.") from exc

    user = db.get(User, payload["sub"])
    if user is None:
        raise AppError(401, "invalid_token", "Your session is invalid or has expired.")
    if not user.is_active:
        raise AppError(403, "account_disabled", "This account has been disabled.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_super_admin(user: CurrentUser) -> User:
    if user.platform_role != PlatformRole.SUPER_ADMIN:
        raise AppError(403, "forbidden", "You do not have permission to perform this action.")
    return user


@dataclass
class OrgContext:
    organization: Organization
    member: OrganizationMember
    user: User

    @property
    def role(self) -> OrgRole:
        return self.member.role


def get_org_context(organization_id: str, db: DbSession, user: CurrentUser) -> OrgContext:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise AppError(404, "organization_not_found", "Organization not found.")
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if member is None:
        raise AppError(404, "organization_not_found", "Organization not found.")
    return OrgContext(organization=organization, member=member, user=user)


def require_org_roles(*roles: OrgRole):
    def dependency(ctx: Annotated[OrgContext, Depends(get_org_context)]) -> OrgContext:
        if ctx.role not in roles:
            raise AppError(
                403, "forbidden", "Your role does not permit this action in this organization."
            )
        return ctx

    return dependency


class Pagination:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


PaginationDep = Annotated[Pagination, Depends(Pagination)]
