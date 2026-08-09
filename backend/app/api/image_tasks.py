from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse

from ..core.auth import CurrentUser, get_current_user
from ..services.image_task_service import image_task_service
from ..services.imagegen_hub_service import imagegen_hub_service
from ..services.user_service import user_service

router = APIRouter(prefix="/api/image-tasks", tags=["image-tasks"])


class ImageTaskGroupRequest(BaseModel):
    child_ids: list[str] = Field(min_length=2, max_length=3)
    prompt: str = Field(min_length=1)


def _present_task(task: dict, current_user: CurrentUser, users: dict | None = None) -> dict:
    """Add display metadata without filtering tasks by provider or exposing secrets."""
    presented = dict(task)
    provider_id = str(presented.get("settings", {}).get("provider_id") or "")
    provider = imagegen_hub_service.get_provider(provider_id) if provider_id else None
    provider_name = str((provider or {}).get("name") or provider_id)
    presented["provider"] = {"provider_id": provider_id, "name": provider_name}
    model_id = str(presented.get("settings", {}).get("model_id") or "")
    presented["model_display"] = "/".join(part for part in (provider_name, model_id) if part)
    if current_user.is_admin():
        owner = (users or {}).get(presented.get("user_id", "")) if users is not None else user_service.get_by_id(str(presented.get("user_id", "")))
        presented["submitted_by"] = {"user_id": presented.get("user_id", ""), "nickname": owner.nickname if owner else "", "email": owner.email if owner else ""}
    return presented


@router.get("")
async def list_image_tasks(current_user: CurrentUser = Depends(get_current_user)):
    tasks = image_task_service.list_for_user(current_user.user_id, current_user.is_admin())
    users = {user.user_id: user for user in user_service.list_users()} if current_user.is_admin() else None
    return {"tasks": [_present_task(task, current_user, users) for task in tasks], "retention_per_user": image_task_service.max_tasks_per_user}


@router.post("/groups", status_code=201)
async def create_image_task_group(request: ImageTaskGroupRequest, current_user: CurrentUser = Depends(get_current_user)):
    try:
        task = image_task_service.create_group(current_user.user_id, request.child_ids, prompt=request.prompt)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"task": _present_task(task, current_user)}


@router.get("/{task_id}")
async def get_image_task(task_id: str, current_user: CurrentUser = Depends(get_current_user)):
    task = image_task_service.get(task_id, current_user.user_id, current_user.is_admin())
    if not task:
        raise HTTPException(status_code=404, detail="Image task not found")
    return {"task": _present_task(task, current_user)}


@router.get("/{task_id}/{kind}/{index}")
async def image_task_file(task_id: str, kind: str, index: int, current_user: CurrentUser = Depends(get_current_user)):
    if kind not in {"reference", "output"}:
        raise HTTPException(status_code=404, detail="File not found")
    path = image_task_service.file(task_id, kind, index, current_user.user_id, current_user.is_admin())
    if not path:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)
