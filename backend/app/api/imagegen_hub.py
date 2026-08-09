"""Image Generation Hub API endpoints.

Provides multi-provider image generation with independent configuration.
Supports OpenAI Chat/Responses, Gemini, and Zizo skill integration.
"""

from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..core.auth import CurrentUser, get_current_user
from ..services.user_service import user_service
from ..services.image_task_service import image_task_service
from ..services.image_generation_queue import image_generation_queue
from ..services.image_quota_service import ImageQuotaExceeded, image_quota_service
from ..services.imagegen_hub_service import (
    ImageGenHubError,
    MAX_REFERENCES,
    imagegen_hub_service,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/imagegen-hub", tags=["imagegen-hub"])


def _user_group(current_user: CurrentUser) -> str:
    account = user_service.get_by_id(current_user.user_id)
    return account.group if account else ""


def _require_model_access(provider_id: str, model_id: str, current_user: CurrentUser) -> None:
    if not imagegen_hub_service.can_access_model(
        provider_id, model_id, current_user.user_id, _user_group(current_user), current_user.is_admin()
    ):
        raise HTTPException(status_code=403, detail="You do not have access to this image model")


def _require_provider_manager(provider_id: str, current_user: CurrentUser) -> None:
    if not imagegen_hub_service.can_manage_provider(provider_id, current_user.user_id, current_user.is_admin()):
        raise HTTPException(status_code=403, detail="Only the provider owner or an administrator can modify it")


# ==================== Schemas ====================


class ModelCapabilities(BaseModel):
    web_search: bool = False
    sequential_image_generation: bool = False


class ModelAccess(BaseModel):
    user_ids: list[str] = Field(default_factory=list)
    groups: list[str] = Field(default_factory=list)


class ProviderAccess(BaseModel):
    server_wide: bool = True
    user_ids: list[str] = Field(default_factory=list)
    groups: list[str] = Field(default_factory=list)
    models: dict[str, ModelAccess] = Field(default_factory=dict)


class ProviderCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    protocol: str = Field(default="openai-chat", pattern="^(openai-chat|openai-responses|openai-images|gemini)$")
    endpoint: str = Field(..., min_length=1)
    api_key: str = ""
    extra_headers: dict[str, str] = Field(default_factory=dict)
    extra_params: dict = Field(default_factory=dict)
    preset: str = ""
    models: list[str] = Field(..., min_length=1, max_length=10)
    use_full_endpoint: bool = False
    model_capabilities: dict[str, ModelCapabilities] = Field(default_factory=dict)
    access_control: ProviderAccess = Field(default_factory=ProviderAccess)


class ModelDiscoveryRequest(BaseModel):
    protocol: str = Field(default="openai-chat", pattern="^(openai-chat|openai-responses|openai-images|gemini)$")
    endpoint: str = Field(..., min_length=1)
    api_key: str = ""
    extra_headers: dict[str, str] = Field(default_factory=dict)
    extra_params: dict = Field(default_factory=dict)
    preset: str = ""
    use_full_endpoint: bool = False


class ModelConnectionTestRequest(ModelDiscoveryRequest):
    model_id: str = Field(..., min_length=1, max_length=256)


class ProviderUpdateRequest(BaseModel):
    name: Optional[str] = None
    protocol: Optional[str] = None
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    extra_headers: Optional[dict[str, str]] = None
    extra_params: Optional[dict] = None
    preset: Optional[str] = None
    use_full_endpoint: Optional[bool] = None
    models: Optional[list[str]] = Field(default=None, min_length=1, max_length=10)
    model_capabilities: Optional[dict[str, ModelCapabilities]] = None
    access_control: Optional[ProviderAccess] = None


class AddModelRequest(BaseModel):
    model_id: str = Field(..., min_length=1, max_length=256)
    capabilities: ModelCapabilities = Field(default_factory=ModelCapabilities)


class GenerateRequest(BaseModel):
    provider_id: str
    model_id: str
    prompt: str = Field(..., min_length=1, max_length=16000)
    negative_prompt: str = ""
    size: str = "1024x1024"
    n: int = Field(default=1, ge=1, le=15)
    enable_web_search: bool = False
    sequential_image_generation: bool = False


class GenerateModelRequest(BaseModel):
    provider_id: str
    model_id: str
    enable_web_search: bool = False
    sequential_image_generation: bool = False


class GenerateMultiRequest(BaseModel):
    models: list[GenerateModelRequest] = Field(min_length=2, max_length=3)
    prompt: str = Field(..., min_length=1, max_length=16000)
    negative_prompt: str = ""
    size: str = "1024x1024"
    n: int = Field(default=1, ge=1, le=15)
    enable_web_search: bool = False
    sequential_image_generation: bool = False


# ==================== Provider CRUD ====================


@router.get("/providers")
async def list_providers(current_user: CurrentUser = Depends(get_current_user)):
    providers = imagegen_hub_service.list_providers()
    if current_user.is_admin():
        return {"providers": providers}
    account = user_service.get_by_id(current_user.user_id)
    group = account.group if account else ""
    visible = []
    for provider in providers:
        allowed_models = [model for model in provider.get("models", []) if imagegen_hub_service.can_access_model(provider["provider_id"], model, current_user.user_id, group)]
        if allowed_models:
            public_provider = dict(provider)
            public_provider["models"] = allowed_models
            public_provider["model_capabilities"] = {model: provider.get("model_capabilities", {}).get(model, {}) for model in allowed_models}
            public_provider["access_control"] = {"server_wide": False, "user_ids": [], "groups": [], "models": {}}
            visible.append(public_provider)
    return {"providers": visible}


@router.post("/providers")
async def create_provider(
    request: ProviderCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        data = request.model_dump()
        data["owner_id"] = current_user.user_id
        if not current_user.is_admin():
            data["access_control"] = {"server_wide": False, "user_ids": [], "groups": [], "models": {}}
        result = imagegen_hub_service.add_provider(data)
        return result
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/providers/{provider_id}")
async def get_provider(
    provider_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    provider = imagegen_hub_service.get_provider(provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if imagegen_hub_service.can_manage_provider(provider_id, current_user.user_id, current_user.is_admin()):
        detailed = imagegen_hub_service.provider_with_secret(provider_id)
        if detailed and not current_user.is_admin():
            detailed["access_control"] = {"server_wide": False, "user_ids": [], "groups": [], "models": {}}
        return detailed
    if not any(imagegen_hub_service.can_access_model(provider_id, model, current_user.user_id, _user_group(current_user)) for model in provider.get("models", [])):
        raise HTTPException(status_code=404, detail="Provider not found")
    public_provider = dict(provider)
    public_provider["access_control"] = {"server_wide": False, "user_ids": [], "groups": [], "models": {}}
    return public_provider


@router.put("/providers/{provider_id}")
async def update_provider(
    provider_id: str,
    request: ProviderUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_provider_manager(provider_id, current_user)
    try:
        data = {k: v for k, v in request.model_dump().items() if v is not None}
        if not current_user.is_admin():
            data.pop("access_control", None)
        return imagegen_hub_service.update_provider(provider_id, data)
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/providers/{provider_id}")
async def delete_provider(
    provider_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_provider_manager(provider_id, current_user)
    if not imagegen_hub_service.delete_provider(provider_id):
        raise HTTPException(status_code=404, detail="Provider not found")
    return {"status": "deleted"}


# ==================== Model Management ====================


@router.post("/discover-models")
async def discover_models(
    request: ModelDiscoveryRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        models = await imagegen_hub_service.discover_models(request.model_dump())
        if not models:
            raise ImageGenHubError("The provider returned an empty model list")
        return {"models": models, "count": len(models)}
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/test-model")
async def test_model_connection(
    request: ModelConnectionTestRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        data = request.model_dump(exclude={"model_id"})
        return await imagegen_hub_service.test_unsaved_model(data, request.model_id)
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/providers/{provider_id}/models")
async def list_models(
    provider_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    provider = imagegen_hub_service.get_provider(provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if not imagegen_hub_service.can_manage_provider(provider_id, current_user.user_id, current_user.is_admin()) and not any(
        imagegen_hub_service.can_access_model(provider_id, model, current_user.user_id, _user_group(current_user)) for model in provider.get("models", [])
    ):
        raise HTTPException(status_code=404, detail="Provider not found")
    return {"models": provider.get("models", [])}


@router.post("/providers/{provider_id}/models")
async def add_model(
    provider_id: str,
    request: AddModelRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_provider_manager(provider_id, current_user)
    try:
        return imagegen_hub_service.add_model(provider_id, request.model_id, request.capabilities.model_dump())
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/providers/{provider_id}/models/{model_id}")
async def remove_model(
    provider_id: str,
    model_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_provider_manager(provider_id, current_user)
    if not imagegen_hub_service.remove_model(provider_id, model_id):
        raise HTTPException(status_code=404, detail="Model not found")
    return {"status": "removed"}


@router.post("/providers/{provider_id}/fetch-models")
async def fetch_available_models(
    provider_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_provider_manager(provider_id, current_user)
    try:
        models = await imagegen_hub_service.fetch_available_models(provider_id)
        return {"models": models, "count": len(models)}
    except ImageGenHubError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== Image Generation ====================


@router.post("/generate", status_code=202)
async def generate_images(
    request: GenerateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_model_access(request.provider_id, request.model_id, current_user)
    try:
        reservation = image_quota_service.reserve(current_user.user_id, request.n)
    except ImageQuotaExceeded as error:
        raise HTTPException(status_code=429, detail={"message": str(error), "quota": error.status}) from error
    try:
        task = image_task_service.create(current_user.user_id, source="imagegen-hub", prompt=request.prompt, settings_data=request.model_dump(exclude={"prompt"}))
        image_generation_queue.enqueue(task["task_id"])
    except Exception:
        image_quota_service.release(current_user.user_id, reservation)
        raise
    return {"task_id": task["task_id"], "status": "queued", "message": "Image generation task submitted"}


def _create_multi_tasks(current_user: CurrentUser, request: GenerateMultiRequest, reference_paths: list[Path] | None = None) -> dict:
    if len({(model.provider_id, model.model_id) for model in request.models}) != len(request.models):
        raise HTTPException(status_code=400, detail="Select different models for multi-model generation")
    for model in request.models:
        _require_model_access(model.provider_id, model.model_id, current_user)
    reservation = image_quota_service.reserve(current_user.user_id, request.n * len(request.models))
    try:
        children = []
        for model in request.models:
            settings_data = request.model_dump(exclude={"models", "prompt"}) | {"provider_id": model.provider_id, "model_id": model.model_id, "enable_web_search": model.enable_web_search, "sequential_image_generation": model.sequential_image_generation}
            children.append(image_task_service.create(current_user.user_id, source="imagegen-hub", prompt=request.prompt, reference_paths=reference_paths, settings_data=settings_data, prune=False))
        group = image_task_service.create_group(current_user.user_id, [task["task_id"] for task in children], prompt=request.prompt)
        for child in children:
            image_generation_queue.enqueue(child["task_id"])
        return {"task_id": group["task_id"], "child_task_ids": [task["task_id"] for task in children], "status": "queued", "message": "Multi-model image generation task submitted"}
    except Exception:
        image_quota_service.release(current_user.user_id, reservation)
        raise


@router.post("/generate-multi", status_code=202)
async def generate_multi_images(request: GenerateMultiRequest, current_user: CurrentUser = Depends(get_current_user)):
    try:
        return _create_multi_tasks(current_user, request)
    except ImageQuotaExceeded as error:
        raise HTTPException(status_code=429, detail={"message": str(error), "quota": error.status}) from error


@router.post("/generate-multi-with-references", status_code=202)
async def generate_multi_with_references(
    models: str = Form(...), prompt: str = Form(...), negative_prompt: str = Form(""), size: str = Form("1024x1024"), n: int = Form(1),
    enable_web_search: bool = Form(False), sequential_image_generation: bool = Form(False), files: list[UploadFile] = File(...), current_user: CurrentUser = Depends(get_current_user),
):
    if len(files) > MAX_REFERENCES:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_REFERENCES} reference images")
    try:
        request = GenerateMultiRequest(models=json.loads(models), prompt=prompt, negative_prompt=negative_prompt, size=size, n=n, enable_web_search=enable_web_search, sequential_image_generation=sequential_image_generation)
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail="Invalid multi-model request") from error
    ref_paths = []
    try:
        for file in files:
            ref_paths.append(imagegen_hub_service.save_upload(await file.read(), file.filename or "ref.png"))
        return _create_multi_tasks(current_user, request, ref_paths)
    except ImageQuotaExceeded as error:
        raise HTTPException(status_code=429, detail={"message": str(error), "quota": error.status}) from error
    finally:
        for path in ref_paths:
            path.unlink(missing_ok=True)


@router.post("/generate-with-references", status_code=202)
async def generate_with_references(
    provider_id: str = Form(...),
    model_id: str = Form(...),
    prompt: str = Form(...),
    negative_prompt: str = Form(""),
    size: str = Form("1024x1024"),
    n: int = Form(1),
    enable_web_search: bool = Form(False),
    sequential_image_generation: bool = Form(False),
    files: list[UploadFile] = File(...),
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_model_access(provider_id, model_id, current_user)
    if len(files) > MAX_REFERENCES:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_REFERENCES} reference images")
    try:
        reservation = image_quota_service.reserve(current_user.user_id, n)
    except ImageQuotaExceeded as error:
        raise HTTPException(status_code=429, detail={"message": str(error), "quota": error.status}) from error
    # Save uploaded files
    ref_paths: list[Path] = []
    try:
        for f in files:
            data = await f.read()
            path = imagegen_hub_service.save_upload(data, f.filename or "ref.png")
            ref_paths.append(path)
    except Exception:
        image_quota_service.release(current_user.user_id, reservation)
        raise

    try:
        task = image_task_service.create(current_user.user_id, source="imagegen-hub", prompt=prompt, reference_paths=ref_paths, settings_data={"provider_id": provider_id, "model_id": model_id, "negative_prompt": negative_prompt, "size": size, "n": n, "enable_web_search": enable_web_search, "sequential_image_generation": sequential_image_generation})
        image_generation_queue.enqueue(task["task_id"])
        return {"task_id": task["task_id"], "status": "queued", "message": "Image generation task submitted"}
    except Exception:
        image_quota_service.release(current_user.user_id, reservation)
        raise
    finally:
        # Clean up uploaded refs
        for p in ref_paths:
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass


@router.get("/images/{filename}")
async def get_generated_image(
    filename: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    # Search in generated and uploads
    for subdir in ["generated", "uploads"]:
        path = imagegen_hub_service.save_result.__func__.__annotations__  # noqa: just for type
    from pathlib import Path as P
    data_dir = P("data/imagegen-hub")
    for subdir in ["generated", "uploads"]:
        path = data_dir / subdir / filename
        if path.exists():
            media_types = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
            return FileResponse(path, media_type=media_types.get(path.suffix.lower(), "image/png"))
    raise HTTPException(status_code=404, detail="Image not found")


# ==================== All Models Summary ====================


@router.get("/all-models")
async def list_all_configured_models(current_user: CurrentUser = Depends(get_current_user)):
    """Return all configured models across providers as 'provider_name/model_id' list."""
    models = imagegen_hub_service.list_accessible_models(current_user.user_id, _user_group(current_user), current_user.is_admin())
    return {"models": models}
