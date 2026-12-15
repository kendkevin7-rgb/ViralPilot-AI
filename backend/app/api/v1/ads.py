from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import DbSession, OrgContext, get_org_context, require_org_roles
from app.core.errors import AppError
from app.models import OrgRole
from app.schemas.ad import (
    AdAssetPublic,
    AdProjectCreate,
    AdProjectDetail,
    AdProjectSummary,
    AdProjectUpdate,
    AdVariantUpdate,
    GenerateAdRequest,
)
from app.schemas.common import Message
from app.services import ad_service, ad_storage

router = APIRouter(
    prefix="/organizations/{organization_id}/ad-projects", tags=["AI Ad Studio"]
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
ManagerCtx = Annotated[
    OrgContext,
    Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.MARKETING_MANAGER)),
]
OwnerAdminCtx = Annotated[OrgContext, Depends(require_org_roles(OrgRole.OWNER, OrgRole.ADMIN))]


@router.get("", response_model=list[AdProjectSummary])
def list_projects(ctx: MemberCtx, db: DbSession) -> list[AdProjectSummary]:
    return ad_service.list_projects(db, ctx.organization)


@router.post("", response_model=AdProjectDetail, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: AdProjectCreate, ctx: EditorCtx, db: DbSession, request: Request
) -> AdProjectDetail:
    project = ad_service.create_project(db, ctx.organization, ctx.user, payload, request)
    return ad_service.project_detail(db, project)


@router.get("/{project_id}", response_model=AdProjectDetail)
def get_project(project_id: str, ctx: MemberCtx, db: DbSession) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    return ad_service.project_detail(db, project)


@router.patch("/{project_id}", response_model=AdProjectDetail)
def update_project(
    project_id: str,
    payload: AdProjectUpdate,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    project = ad_service.update_project(
        db, ctx.organization, ctx.user, project, payload, request
    )
    return ad_service.project_detail(db, project)


@router.delete("/{project_id}", response_model=Message)
def delete_project(
    project_id: str, ctx: OwnerAdminCtx, db: DbSession, request: Request
) -> Message:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    ad_service.delete_project(db, ctx.organization, ctx.user, project, request)
    return Message(message="Ad project deleted.")


@router.post("/{project_id}/generate", response_model=AdProjectDetail)
def generate(
    project_id: str,
    payload: GenerateAdRequest,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    project = ad_service.generate_variants(
        db, ctx.organization, ctx.user, project, payload.platforms, request
    )
    return ad_service.project_detail(db, project)


@router.patch("/{project_id}/variants/{variant_id}", response_model=AdProjectDetail)
def update_variant(
    project_id: str,
    variant_id: str,
    payload: AdVariantUpdate,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    variant = next((item for item in project.variants if item.id == variant_id), None)
    if variant is None:
        raise AppError(404, "ad_variant_not_found", "Ad variation not found.")
    ad_service.update_variant(db, ctx.organization, ctx.user, project, variant, payload, request)
    return ad_service.project_detail(db, project)


@router.post("/{project_id}/variants/{variant_id}/approve", response_model=AdProjectDetail)
def approve_variant(
    project_id: str, variant_id: str, ctx: ManagerCtx, db: DbSession, request: Request
) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    variant = next((item for item in project.variants if item.id == variant_id), None)
    if variant is None:
        raise AppError(404, "ad_variant_not_found", "Ad variation not found.")
    ad_service.approve_variant(
        db, ctx.organization, ctx.user, project, variant, True, request
    )
    return ad_service.project_detail(db, project)


@router.post("/{project_id}/variants/{variant_id}/unapprove", response_model=AdProjectDetail)
def unapprove_variant(
    project_id: str, variant_id: str, ctx: ManagerCtx, db: DbSession, request: Request
) -> AdProjectDetail:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    variant = next((item for item in project.variants if item.id == variant_id), None)
    if variant is None:
        raise AppError(404, "ad_variant_not_found", "Ad variation not found.")
    ad_service.approve_variant(
        db, ctx.organization, ctx.user, project, variant, False, request
    )
    return ad_service.project_detail(db, project)


@router.post(
    "/{project_id}/assets", response_model=AdAssetPublic, status_code=status.HTTP_201_CREATED
)
def upload_asset(
    project_id: str,
    ctx: EditorCtx,
    db: DbSession,
    request: Request,
    file: UploadFile = File(...),
) -> AdAssetPublic:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    asset = ad_service.add_asset(db, ctx.organization, ctx.user, project, file, request)
    return AdAssetPublic.model_validate(asset)


@router.get("/{project_id}/assets/{asset_id}/file", response_class=FileResponse)
def download_asset(
    project_id: str, asset_id: str, ctx: MemberCtx, db: DbSession
) -> FileResponse:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    asset = ad_service.get_asset(db, project, asset_id)
    path = ad_storage.resolve_asset_path(asset)
    return FileResponse(
        path,
        media_type=asset.content_type,
        filename=asset.filename,
        content_disposition_type="inline",
    )


@router.delete("/{project_id}/assets/{asset_id}", response_model=Message)
def delete_asset(
    project_id: str, asset_id: str, ctx: EditorCtx, db: DbSession, request: Request
) -> Message:
    project = ad_service.get_project(db, ctx.organization.id, project_id)
    asset = ad_service.get_asset(db, project, asset_id)
    ad_service.delete_asset(db, ctx.organization, ctx.user, project, asset, request)
    return Message(message="Asset deleted.")


__all__ = ["router"]
