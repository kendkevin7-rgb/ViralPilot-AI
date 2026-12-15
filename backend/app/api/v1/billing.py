from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.models import OrgRole
from app.schemas.billing import (
    BillingCheckoutRequest,
    BillingCheckoutResponse,
    BillingOverview,
    BillingWebhookResult,
)
from app.services import billing_service

router = APIRouter(prefix="/organizations/{organization_id}/billing", tags=["Billing"])
webhook_router = APIRouter(prefix="/billing", tags=["Billing"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
OwnerCtx = Annotated[OrgContext, Depends(require_org_roles(OrgRole.OWNER))]


@router.get("", response_model=BillingOverview)
def billing_overview(ctx: MemberCtx, db: DbSession) -> BillingOverview:
    return billing_service.overview(db, ctx.organization, ctx.user)


@router.post("/checkout", response_model=BillingCheckoutResponse)
def billing_checkout(
    payload: BillingCheckoutRequest,
    ctx: OwnerCtx,
    db: DbSession,
    request: Request,
) -> BillingCheckoutResponse:
    return billing_service.checkout(
        db, ctx.organization, ctx.user, payload.plan, request
    )


@webhook_router.post("/webhook", response_model=BillingWebhookResult)
async def billing_webhook(request: Request, db: DbSession) -> BillingWebhookResult:
    body = await request.body()
    return billing_service.handle_webhook(db, request.headers, body)
