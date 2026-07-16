"""Admin user management endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from ..core.auth import CurrentUser, require_admin
from ..schemas.auth import UserCreateRequest, UserUpdateRequest
from ..services.user_service import user_service

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/")
async def list_users(_: CurrentUser = Depends(require_admin)):
    return {"users": [user.to_dict() for user in user_service.list_users()]}


@router.post("/")
async def create_user(
    request: UserCreateRequest,
    _: CurrentUser = Depends(require_admin),
):
    try:
        user = user_service.create_user(
            email=request.email,
            name=request.name,
            nickname=request.nickname,
            password=request.password,
            role=request.role,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "created", "user": user.to_dict()}


@router.put("/{user_id}")
async def update_user(
    user_id: str,
    request: UserUpdateRequest,
    current_user: CurrentUser = Depends(require_admin),
):
    if user_id == current_user.user_id and request.status and request.status.value == "disabled":
        raise HTTPException(status_code=400, detail="Admin cannot disable self")
    try:
        user = user_service.update_user(
            user_id,
            name=request.name,
            role=request.role,
            status=request.status,
            password=request.password,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"status": "updated", "user": user.to_dict()}
