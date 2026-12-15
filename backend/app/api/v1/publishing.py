from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.models import OrgRole, PublishingStatus
from app.schemas.publishing import (
    PublishingBulkCreate,
    PublishingJobCreate,
    PublishingJobDetail,
    PublishingJobPublic,
    PublishingOptions,
)
from app.services import publishing_service

router = APIRouter(
    prefix="/organizations/{organization_id}/publishing-jobs", tags=["Publishing"]
)

MemberCtx = Annotated[OrgContext, Depends(get_org_context)]
EditorCtx = Annotated[
    OrgContext,
    Depends(
        require_org_roles(
            OrgRole.OWNER,
            OrgRole.ADMIN,
            OrgRole.MARKETING_MANAGER,
            OrgRole.CONTENT_CREATOR,
        )
    ),
]


@router.get("/options", response_model=PublishingOptions)
def publishing_options(ctx: MemberCtx, db: DbSession) -> PublishingOptions:
    return publishing_service.options(db, ctx.organization)


@router.get("", response_model=list[PublishingJobPublic])
def list_jobs(
    ctx: MemberCtx,
    db: DbSession,
    job_status: Annotated[list[PublishingStatus] | None, Query(alias="status")] = None,
    start: Annotated[datetime | None, Query()] = None,
    end: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[PublishingJobPublic]:
    jobs = publishing_service.list_jobs(
        db, ctx.organization, statuses=job_status, start=start, end=end, limit=limit
    )
    return [publishing_service.serialize_job(job) for job in jobs]


@router.post(
    "", response_model=list[PublishingJobPublic], status_code=status.HTTP_201_CREATED
)
def create_jobs(
    payload: PublishingJobCreate,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> list[PublishingJobPublic]:
    jobs = publishing_service.create_jobs(
        db, ctx.organization, ctx.user, payload, request
    )
    return [publishing_service.serialize_job(job) for job in jobs]


@router.post(
    "/bulk", response_model=list[PublishingJobPublic], status_code=status.HTTP_201_CREATED
)
def create_bulk_jobs(
    payload: PublishingBulkCreate,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> list[PublishingJobPublic]:
    jobs = publishing_service.create_bulk_jobs(
        db, ctx.organization, ctx.user, payload, request
    )
    return [publishing_service.serialize_job(job) for job in jobs]


@router.get("/{job_id}", response_model=PublishingJobDetail)
def get_job(job_id: str, ctx: MemberCtx, db: DbSession) -> PublishingJobDetail:
    job = publishing_service.get_job(db, ctx.organization.id, job_id)
    return publishing_service.serialize_job(job, include_attempts=True)


@router.post("/{job_id}/cancel", response_model=PublishingJobDetail)
def cancel_job(
    job_id: str, ctx: EditorCtx, db: DbSession, request: Request
) -> PublishingJobDetail:
    job = publishing_service.get_job(db, ctx.organization.id, job_id)
    job = publishing_service.cancel_job(
        db, ctx.organization, ctx.user, job, request
    )
    return publishing_service.serialize_job(job, include_attempts=True)


@router.post("/{job_id}/retry", response_model=PublishingJobDetail)
def retry_job(
    job_id: str, ctx: EditorCtx, db: DbSession, request: Request
) -> PublishingJobDetail:
    job = publishing_service.get_job(db, ctx.organization.id, job_id)
    job = publishing_service.retry_job(db, ctx.organization, ctx.user, job, request)
    return publishing_service.serialize_job(job, include_attempts=True)


__all__ = ["router"]
