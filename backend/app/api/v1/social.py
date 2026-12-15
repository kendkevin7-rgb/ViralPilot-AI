import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AdPlatform, OrgRole
from app.schemas.common import Message
from app.schemas.social import ConnectStartResponse, SocialAccountOverview, SocialAccountPublic
from app.services import social_service

logger = logging.getLogger("viralpilot.social_api")

router = APIRouter(
    prefix="/organizations/{organization_id}/social-accounts", tags=["Social Accounts"]
)
oauth_router = APIRouter(prefix="/social-oauth", tags=["Social OAuth"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("", response_model=SocialAccountOverview)
def overview(ctx: MemberCtx, db: DbSession) -> SocialAccountOverview:
    return social_service.overview(db, ctx.organization)


@router.post("/connect/{platform}", response_model=ConnectStartResponse)
def start_connection(
    platform: AdPlatform,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> ConnectStartResponse:
    return social_service.start_connection(
        db, ctx.organization, ctx.user, platform, request
    )


@router.delete("/{account_id}", response_model=Message)
def disconnect(
    account_id: str,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> Message:
    account = social_service.get_account(db, ctx.organization.id, account_id)
    social_service.disconnect_account(db, ctx.organization, ctx.user, account, request)
    return Message(message="Social account disconnected.")


@router.post("/{account_id}/refresh", response_model=SocialAccountPublic)
def refresh_account(
    account_id: str, ctx: ManagerCtx, db: DbSession, request: Request
) -> SocialAccountPublic:
    account = social_service.get_account(db, ctx.organization.id, account_id)
    refreshed = social_service.refresh_account_tokens(
        db, ctx.organization, ctx.user, account, request
    )
    return social_service.serialize_account(refreshed)


@router.post("/{account_id}/check", response_model=SocialAccountPublic)
def check_health(
    account_id: str,
    ctx: ManagerCtx,
    db: DbSession,
    request: Request,
) -> SocialAccountPublic:
    account = social_service.get_account(db, ctx.organization.id, account_id)
    account = social_service.check_account_health(
        db, ctx.organization, ctx.user, account, request
    )
    return social_service.serialize_account(account)


@oauth_router.get("/callback")
def oauth_callback(
    db: DbSession,
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    settings = get_settings()
    redirect_base = f"{settings.frontend_base_url.rstrip('/')}/social"
    if error:
        logger.warning("social.oauth.denied error=%s", error)
        return RedirectResponse(f"{redirect_base}?error=provider_denied", status_code=303)
    if not code or not state:
        return RedirectResponse(f"{redirect_base}?error=invalid_callback", status_code=303)
    try:
        account = social_service.complete_connection(
            db, code=code, state=state, request=request
        )
    except AppError as exc:
        logger.warning("social.oauth.failed code=%s message=%s", exc.code, exc.message)
        return RedirectResponse(f"{redirect_base}?error={exc.code}", status_code=303)
    return RedirectResponse(
        f"{redirect_base}?connected={account.platform.value}", status_code=303
    )


__all__ = ["oauth_router", "router"]
