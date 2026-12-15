from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.core.plans import require_feature
from app.models import OrgRole
from app.schemas.assistant import (
    AssistantContextSummary,
    AssistantHistory,
    AssistantQuestion,
    AssistantReply,
    AssistantSuggestions,
)
from app.schemas.common import Message
from app.services import assistant_service

router = APIRouter(prefix="/organizations/{organization_id}/assistant", tags=["AI Assistant"])

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]


@router.get("", response_model=AssistantHistory)
def assistant_history(ctx: MemberCtx, db: DbSession) -> AssistantHistory:
    require_feature(ctx.organization.plan, "ai_assistant")
    return assistant_service.history(db, ctx.organization)


@router.post("/messages", response_model=AssistantReply)
def ask_assistant(
    payload: AssistantQuestion, ctx: MemberCtx, db: DbSession
) -> AssistantReply:
    require_feature(ctx.organization.plan, "ai_assistant")
    return assistant_service.ask(db, ctx.organization, ctx.user, payload.question.strip())


@router.delete("/messages", response_model=Message)
def clear_assistant_history(
    ctx: ManagerCtx, db: DbSession, request: Request
) -> Message:
    require_feature(ctx.organization.plan, "ai_assistant")
    deleted = assistant_service.clear_history(db, ctx.organization, ctx.user, request)
    return Message(message=f"Cleared {deleted} assistant message(s).")


@router.get("/suggestions", response_model=AssistantSuggestions)
def assistant_suggestions(ctx: MemberCtx) -> AssistantSuggestions:
    require_feature(ctx.organization.plan, "ai_assistant")
    return AssistantSuggestions(items=assistant_service.suggestions())


@router.get("/context", response_model=AssistantContextSummary)
def assistant_context(ctx: MemberCtx, db: DbSession) -> AssistantContextSummary:
    require_feature(ctx.organization.plan, "ai_assistant")
    return assistant_service.context_summary(db, ctx.organization)
