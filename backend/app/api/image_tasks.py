from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..core.auth import CurrentUser, get_current_user
from ..services.image_task_service import image_task_service
from ..services.user_service import user_service

router = APIRouter(prefix="/api/image-tasks", tags=["image-tasks"])


@router.get("")
async def list_image_tasks(current_user: CurrentUser = Depends(get_current_user)):
    tasks = image_task_service.list_for_user(current_user.user_id, current_user.is_admin())
    if current_user.is_admin():
        users = {user.user_id: user for user in user_service.list_users()}
        for task in tasks:
            owner = users.get(task.get("user_id", ""))
            task["submitted_by"] = {"user_id": task.get("user_id", ""), "nickname": owner.nickname if owner else "", "email": owner.email if owner else ""}
    return {"tasks": tasks, "retention_per_user": image_task_service.max_tasks_per_user}


@router.get("/{task_id}")
async def get_image_task(task_id: str, current_user: CurrentUser = Depends(get_current_user)):
    task = image_task_service.get(task_id, current_user.user_id, current_user.is_admin())
    if not task:
        raise HTTPException(status_code=404, detail="Image task not found")
    if current_user.is_admin():
        owner = user_service.get_by_id(str(task.get("user_id", "")))
        task["submitted_by"] = {"user_id": task.get("user_id", ""), "nickname": owner.nickname if owner else "", "email": owner.email if owner else ""}
    return {"task": task}


@router.get("/{task_id}/{kind}/{index}")
async def image_task_file(task_id: str, kind: str, index: int, current_user: CurrentUser = Depends(get_current_user)):
    if kind not in {"reference", "output"}:
        raise HTTPException(status_code=404, detail="File not found")
    path = image_task_service.file(task_id, kind, index, current_user.user_id, current_user.is_admin())
    if not path:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)
