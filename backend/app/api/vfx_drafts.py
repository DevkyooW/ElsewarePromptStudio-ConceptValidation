"""VFX image-generation draft endpoints.

Drafts let users generate images through a third-party image model without
waiting at the UI. Generation runs asynchronously; returned images land in
their draft automatically. Confirming an image (with a user-provided name and
description) imports it into the project VFX reference library.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..core.auth import CurrentUser, get_current_user
from ..models.project import ProjectCapability
from ..schemas.project import (
    VfxDraftConfirmRequest,
    VfxDraftCreateRequest,
    VfxDraftUpdateRequest,
)
from ..services.imagegen_hub_service import imagegen_hub_service
from ..services.user_service import user_service
from ..services.vfx_draft_service import VfxDraftError, vfx_draft_service
from .projects import _require_capability

router = APIRouter(prefix="/api/projects", tags=["vfx-drafts"])


def _preferences_for(user: CurrentUser) -> dict:
    account = user_service.get_by_id(user.user_id)
    return account.preferences if account else {}


def _user_group(user: CurrentUser) -> str:
    account = user_service.get_by_id(user.user_id)
    return account.group if account else ""


def _ensure_model_access(user: CurrentUser, provider_id: str, model_id: str) -> None:
    if not provider_id or not model_id:
        raise HTTPException(status_code=400, detail="Select an image model from Image Generation Hub")
    if not imagegen_hub_service.can_access_model(provider_id, model_id, user.user_id, _user_group(user), user.is_admin()):
        raise HTTPException(status_code=403, detail="You do not have access to this image model")


@router.get("/{project_id}/vfx-drafts/status")
async def imagegen_status(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    models = imagegen_hub_service.list_accessible_models(current_user.user_id, _user_group(current_user), current_user.is_admin())
    return {"configured": bool(models), "source": "imagegen-hub", "models": models}


@router.get("/{project_id}/vfx-drafts")
async def list_drafts(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    return {"drafts": vfx_draft_service.list_drafts(project_id)}


@router.post("/{project_id}/vfx-drafts")
async def create_draft(
    project_id: str,
    request: VfxDraftCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if request.auto_generate or request.provider_id or request.model_id:
        _ensure_model_access(current_user, request.provider_id, request.model_id)
    try:
        draft = vfx_draft_service.create_draft(
            project_id,
            current_user.user_id,
            prompt=request.prompt,
            title=request.title,
            negative_prompt=request.negative_prompt,
            reference_ids=request.reference_ids,
            images_per_request=request.images_per_request,
            auto_generate=request.auto_generate,
            provider_id=request.provider_id,
            model_id=request.model_id,
            size=request.size,
            enable_web_search=request.enable_web_search,
            sequential_image_generation=request.sequential_image_generation,
        )
    except VfxDraftError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if draft["auto_generate"]:
        draft = vfx_draft_service.schedule_generation(
            project_id, draft["draft_id"], _preferences_for(current_user)
        )
    return {"draft": draft}


@router.get("/{project_id}/vfx-drafts/{draft_id}")
async def get_draft(
    project_id: str, draft_id: str, current_user: CurrentUser = Depends(get_current_user)
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    draft = vfx_draft_service.get_draft(project_id, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"draft": draft}


@router.patch("/{project_id}/vfx-drafts/{draft_id}")
async def update_draft(
    project_id: str,
    draft_id: str,
    request: VfxDraftUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    changes = request.model_dump(exclude_unset=True)
    target_provider = changes.get("provider_id")
    target_model = changes.get("model_id")
    existing = vfx_draft_service.get_draft(project_id, draft_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Draft not found")
    if target_provider or target_model:
        _ensure_model_access(current_user, target_provider or existing.get("provider_id", ""), target_model or existing.get("model_id", ""))
    try:
        draft = vfx_draft_service.update_draft(project_id, draft_id, **changes)
    except VfxDraftError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    # Turning the auto switch back on re-arms generation for empty drafts.
    if changes.get("auto_generate") and not draft.get("images"):
        draft = vfx_draft_service.schedule_generation(
            project_id, draft_id, _preferences_for(current_user)
        )
    return {"draft": draft}


@router.post("/{project_id}/vfx-drafts/{draft_id}/generate")
async def generate_draft(
    project_id: str, draft_id: str, current_user: CurrentUser = Depends(get_current_user)
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if not vfx_draft_service.get_draft(project_id, draft_id):
        raise HTTPException(status_code=404, detail="Draft not found")
    stored = vfx_draft_service.get_draft(project_id, draft_id)
    _ensure_model_access(current_user, stored.get("provider_id", ""), stored.get("model_id", ""))
    draft = vfx_draft_service.schedule_generation(
        project_id, draft_id, _preferences_for(current_user)
    )
    return {"draft": draft}


@router.get("/{project_id}/vfx-drafts/{draft_id}/images/{image_id}/file")
async def draft_image_file(
    project_id: str,
    draft_id: str,
    image_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    path = vfx_draft_service.image_path(project_id, draft_id, image_id)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    media_types = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}
    return FileResponse(path, media_type=media_types.get(path.suffix.lower(), "image/png"))


@router.post("/{project_id}/vfx-drafts/{draft_id}/images/{image_id}/confirm")
async def confirm_draft_image(
    project_id: str,
    draft_id: str,
    image_id: str,
    request: VfxDraftConfirmRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    try:
        draft, reference = vfx_draft_service.confirm_image(
            project_id,
            draft_id,
            image_id,
            name=request.name,
            description=request.description,
            fx_family=request.fx_family,
            category=request.category,
        )
    except VfxDraftError as error:
        message = str(error)
        raise HTTPException(status_code=404 if "not found" in message.lower() else 400, detail=message)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"draft": draft, "reference": reference}


@router.delete("/{project_id}/vfx-drafts/{draft_id}/images/{image_id}")
async def discard_draft_image(
    project_id: str,
    draft_id: str,
    image_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    draft = vfx_draft_service.discard_image(project_id, draft_id, image_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Image not found")
    return {"draft": draft}


@router.delete("/{project_id}/vfx-drafts/{draft_id}")
async def delete_draft(
    project_id: str, draft_id: str, current_user: CurrentUser = Depends(get_current_user)
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if not vfx_draft_service.delete_draft(project_id, draft_id):
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"status": "deleted"}
