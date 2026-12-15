import logging
from dataclasses import asdict
from datetime import datetime

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.core.plans import limits_for
from app.core.security import utcnow
from app.models import (
    AdAsset,
    AdPlatform,
    AdProject,
    AdStatus,
    AdVariant,
    AIUsageEvent,
    Organization,
    User,
)
from app.schemas.ad import (
    AdAssetPublic,
    AdProjectCreate,
    AdProjectDetail,
    AdProjectSummary,
    AdProjectUpdate,
    AdVariantPublic,
    AdVariantUpdate,
    AIProviderPublic,
    AIUsagePublic,
    PlatformFormatPublic,
)
from app.services import ad_storage
from app.services.ai import AdBrief, AIProvider, AIProviderError, build_provider, format_for
from app.services.ai.formats import clean_hashtags
from app.services.audit import record_audit

logger = logging.getLogger("viralpilot.ads")


def _month_period(now: datetime) -> tuple[datetime, datetime]:
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


def usage_snapshot(db: Session, organization: Organization, provider: AIProvider) -> AIUsagePublic:
    start, end = _month_period(utcnow())
    used = int(
        db.scalar(
            select(func.count())
            .select_from(AIUsageEvent)
            .where(
                AIUsageEvent.organization_id == organization.id,
                AIUsageEvent.created_at >= start,
                AIUsageEvent.created_at < end,
            )
        )
        or 0
    )
    limit = limits_for(organization.plan).ai_generations_per_month
    return AIUsagePublic(
        used=used,
        limit=limit,
        remaining=max(limit - used, 0),
        period_start=start,
        resets_at=end,
        provider=provider.name,
        provider_model=provider.model,
        provider_is_mock=provider.is_mock,
    )


def provider_status() -> AIProviderPublic:
    provider = build_provider()
    return AIProviderPublic(
        name=provider.name,
        model=provider.model,
        is_mock=provider.is_mock,
        configured=not provider.is_mock,
    )


def serialize_variant(variant: AdVariant) -> AdVariantPublic:
    fmt = format_for(AdPlatform(variant.platform))
    return AdVariantPublic(
        id=variant.id,
        platform=variant.platform,
        headline=variant.headline,
        caption=variant.caption,
        description=variant.description,
        cta=variant.cta,
        hashtags=list(variant.hashtags or []),
        script=variant.script,
        provider=variant.provider,
        model=variant.model,
        generation=variant.generation,
        is_edited=variant.is_edited,
        is_approved=variant.is_approved,
        approved_at=variant.approved_at,
        created_at=variant.created_at,
        updated_at=variant.updated_at,
        format=PlatformFormatPublic(**asdict(fmt)),
    )


def _summary(project: AdProject) -> AdProjectSummary:
    platforms: list[AdPlatform] = []
    for variant in project.variants:
        if variant.platform not in platforms:
            platforms.append(AdPlatform(variant.platform))
    return AdProjectSummary(
        id=project.id,
        product_name=project.product_name,
        status=project.status,
        objective=project.objective,
        tone=project.tone,
        target_audience=project.target_audience,
        variant_count=len(project.variants),
        asset_count=len(project.assets),
        platforms=platforms,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def project_detail(db: Session, project: AdProject) -> AdProjectDetail:
    summary = _summary(project)
    provider = build_provider()
    return AdProjectDetail(
        **summary.model_dump(),
        product_description=project.product_description,
        price=project.price,
        promotion=project.promotion,
        variants=[serialize_variant(variant) for variant in project.variants],
        assets=[AdAssetPublic.model_validate(asset) for asset in project.assets],
        usage=usage_snapshot(db, project.organization, provider),
    )


def get_project(db: Session, organization_id: str, project_id: str) -> AdProject:
    project = db.scalar(
        select(AdProject)
        .where(AdProject.id == project_id, AdProject.organization_id == organization_id)
        .options(selectinload(AdProject.variants), selectinload(AdProject.assets))
    )
    if project is None:
        raise AppError(404, "ad_project_not_found", "Ad project not found.")
    return project


def _get_variant(project: AdProject, variant_id: str) -> AdVariant:
    for variant in project.variants:
        if variant.id == variant_id:
            return variant
    raise AppError(404, "ad_variant_not_found", "Ad variation not found.")


def _get_asset(project: AdProject, asset_id: str) -> AdAsset:
    for asset in project.assets:
        if asset.id == asset_id:
            return asset
    raise AppError(404, "asset_not_found", "Asset not found.")


def list_projects(db: Session, organization: Organization) -> list[AdProjectSummary]:
    projects = db.scalars(
        select(AdProject)
        .where(AdProject.organization_id == organization.id)
        .options(selectinload(AdProject.variants), selectinload(AdProject.assets))
        .order_by(AdProject.created_at.desc())
    ).all()
    return [_summary(project) for project in projects]


def create_project(
    db: Session,
    organization: Organization,
    user: User,
    payload: AdProjectCreate,
    request: Request | None,
) -> AdProject:
    project = AdProject(
        organization_id=organization.id,
        created_by_id=user.id,
        product_name=payload.product_name,
        product_description=payload.product_description,
        price=payload.price,
        promotion=payload.promotion,
        target_audience=payload.target_audience,
        objective=payload.objective,
        tone=payload.tone,
        status=AdStatus.DRAFT,
    )
    db.add(project)
    db.flush()
    record_audit(
        db,
        action="ad.created",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_project",
        resource_id=project.id,
        details={"product_name": project.product_name},
        request=request,
    )
    db.commit()
    return get_project(db, organization.id, project.id)


def update_project(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    payload: AdProjectUpdate,
    request: Request | None,
) -> AdProject:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return project

    for field_name, value in changes.items():
        setattr(project, field_name, value)

    reset_approvals = any(variant.is_approved for variant in project.variants)
    if reset_approvals:
        for variant in project.variants:
            variant.is_approved = False
            variant.approved_at = None
            variant.approved_by_id = None
        project.status = AdStatus.GENERATED if project.variants else AdStatus.DRAFT

    record_audit(
        db,
        action="ad.updated",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_project",
        resource_id=project.id,
        details={"fields": sorted(changes.keys()), "approvals_reset": reset_approvals},
        request=request,
    )
    db.commit()
    return get_project(db, organization.id, project.id)


def delete_project(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    request: Request | None,
) -> None:
    stored_paths = [asset.stored_path for asset in project.assets]
    record_audit(
        db,
        action="ad.deleted",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_project",
        resource_id=project.id,
        details={"product_name": project.product_name},
        request=request,
    )
    db.delete(project)
    db.commit()
    for stored_path in stored_paths:
        ad_storage.delete_stored_path(stored_path)


def _recompute_status(project: AdProject) -> None:
    if not project.variants:
        project.status = AdStatus.DRAFT
    elif all(variant.is_approved for variant in project.variants):
        project.status = AdStatus.APPROVED
    else:
        project.status = AdStatus.GENERATED


def generate_variants(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    platforms: list[AdPlatform],
    request: Request | None,
) -> AdProject:
    provider = build_provider()
    usage = usage_snapshot(db, organization, provider)
    if usage.used + len(platforms) > usage.limit:
        raise AppError(
            402,
            "plan_limit_reached",
            (
                f"Your {organization.plan.value.title()} plan allows {usage.limit} AI generations "
                f"per month; {usage.remaining} remaining. Select fewer platforms or upgrade."
            ),
            details={"used": usage.used, "limit": usage.limit, "requested": len(platforms)},
        )

    generated: dict[AdPlatform, tuple] = {}
    for platform in platforms:
        fmt = format_for(platform)
        brief = AdBrief(
            organization_name=organization.name,
            product_name=project.product_name,
            product_description=project.product_description,
            price=project.price,
            promotion=project.promotion,
            target_audience=project.target_audience,
            objective=project.objective.value,
            tone=project.tone,
            platform=platform,
        )
        try:
            content = provider.generate(brief, fmt)
        except AIProviderError as exc:
            raise AppError(502, "ai_provider_error", str(exc)) from exc
        generated[platform] = (content, fmt)

    existing = {variant.platform: variant for variant in project.variants}
    results: list[AdVariant] = []
    for platform, (content, _fmt) in generated.items():
        variant = existing.get(platform)
        if variant is None:
            variant = AdVariant(project_id=project.id, platform=platform, generation=1)
            db.add(variant)
        else:
            variant.generation += 1
            variant.is_edited = False
            variant.is_approved = False
            variant.approved_at = None
            variant.approved_by_id = None
        variant.headline = content.headline
        variant.caption = content.caption
        variant.description = content.description
        variant.cta = content.cta
        variant.hashtags = content.hashtags
        variant.script = content.script
        variant.provider = provider.name
        variant.model = provider.model
        results.append(variant)
        db.add(
            AIUsageEvent(
                organization_id=organization.id,
                project_id=project.id,
                user_id=user.id,
                platform=platform.value,
                provider=provider.name,
            )
        )

    project.status = AdStatus.GENERATED
    record_audit(
        db,
        action="ad.generated",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_project",
        resource_id=project.id,
        details={
            "platforms": [platform.value for platform in platforms],
            "provider": provider.name,
            "provider_model": provider.model,
            "variants": len(results),
        },
        request=request,
    )
    db.commit()
    db.expire_all()
    return get_project(db, organization.id, project.id)


def _validate_field(value: str, field_name: str, max_length: int) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise AppError(422, "validation_error", f"{field_name} cannot be empty.")
    if len(cleaned) > max_length:
        raise AppError(
            422,
            "content_too_long",
            f"{field_name} exceeds this platform's {max_length}-character limit.",
            details={"field": field_name, "max_length": max_length, "actual": len(cleaned)},
        )
    return cleaned


def update_variant(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    variant: AdVariant,
    payload: AdVariantUpdate,
    request: Request | None,
) -> AdVariant:
    fmt = format_for(AdPlatform(variant.platform))
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return variant

    limits = {
        "headline": fmt.max_headline,
        "caption": fmt.max_caption,
        "description": fmt.max_description,
        "cta": fmt.max_cta,
    }
    for field_name, max_length in limits.items():
        if field_name in changes and changes[field_name] is not None:
            changes[field_name] = _validate_field(changes[field_name], field_name, max_length)
    if "hashtags" in changes and changes["hashtags"] is not None:
        changes["hashtags"] = clean_hashtags(changes["hashtags"], fmt.max_hashtags)
    if "script" in changes:
        script = changes["script"]
        if script is not None:
            script = script.strip()
            if len(script) > fmt.max_caption:
                raise AppError(
                    422,
                    "content_too_long",
                    f"Script exceeds this platform's {fmt.max_caption}-character limit.",
                    details={
                        "field": "script",
                        "max_length": fmt.max_caption,
                        "actual": len(script),
                    },
                )
            changes["script"] = script or None

    for field_name, value in changes.items():
        setattr(variant, field_name, value)
    variant.is_edited = True
    variant.is_approved = False
    variant.approved_at = None
    variant.approved_by_id = None
    _recompute_status(project)

    record_audit(
        db,
        action="ad.variant_updated",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_variant",
        resource_id=variant.id,
        details={"fields": sorted(changes.keys()), "platform": variant.platform.value},
        request=request,
    )
    db.commit()
    db.refresh(variant)
    return variant


def approve_variant(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    variant: AdVariant,
    approved: bool,
    request: Request | None,
) -> AdVariant:
    variant.is_approved = approved
    variant.approved_at = utcnow() if approved else None
    variant.approved_by_id = user.id if approved else None
    _recompute_status(project)
    record_audit(
        db,
        action="ad.variant_approved" if approved else "ad.variant_unapproved",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_variant",
        resource_id=variant.id,
        details={"platform": variant.platform.value},
        request=request,
    )
    db.commit()
    db.refresh(variant)
    return variant


def add_asset(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    upload,
    request: Request | None,
) -> AdAsset:
    filename, stored_path, size, kind = ad_storage.save_project_asset(
        organization.id, project.id, upload
    )
    asset = AdAsset(
        project_id=project.id,
        organization_id=organization.id,
        uploaded_by_id=user.id,
        filename=filename,
        stored_path=stored_path,
        content_type=upload.content_type or "application/octet-stream",
        size_bytes=size,
        kind=kind,
    )
    db.add(asset)
    record_audit(
        db,
        action="ad.asset_uploaded",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_asset",
        resource_id=asset.id,
        details={"filename": filename, "size_bytes": size, "kind": kind.value},
        request=request,
    )
    db.commit()
    db.refresh(asset)
    return asset


def get_asset(db: Session, project: AdProject, asset_id: str) -> AdAsset:
    return _get_asset(project, asset_id)


def delete_asset(
    db: Session,
    organization: Organization,
    user: User,
    project: AdProject,
    asset: AdAsset,
    request: Request | None,
) -> None:
    stored_path = asset.stored_path
    record_audit(
        db,
        action="ad.asset_deleted",
        actor_user_id=user.id,
        organization_id=organization.id,
        resource_type="ad_asset",
        resource_id=asset.id,
        details={"filename": asset.filename},
        request=request,
    )
    db.delete(asset)
    db.commit()
    ad_storage.delete_stored_path(stored_path)


__all__ = [
    "add_asset",
    "approve_variant",
    "create_project",
    "delete_asset",
    "delete_project",
    "generate_variants",
    "get_asset",
    "get_project",
    "list_projects",
    "project_detail",
    "provider_status",
    "serialize_variant",
    "update_project",
    "update_variant",
    "usage_snapshot",
]
