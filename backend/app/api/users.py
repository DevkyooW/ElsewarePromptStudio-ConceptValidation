"""Scoped administrator account and password-reset management endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from ..core.auth import CurrentUser, require_admin
from ..models.user import UserRole
from ..schemas.auth import PreferencesImportRequest, TokenIssueRequest, UserCreateRequest, UserUpdateRequest
from ..services.user_service import user_service

router = APIRouter(prefix="/api/users", tags=["users"])


def _manager(current: CurrentUser):
    manager = user_service.get_by_id(current.user_id)
    if not manager or manager.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Administrator access required")
    return manager


def _target_or_404(user_id: str):
    target = user_service.get_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    return target


def _require_target_access(manager, target):
    if target.is_system_admin and target.user_id != manager.user_id:
        raise HTTPException(status_code=403, detail="System administrator cannot be managed")
    if not user_service.can_manage(manager, target):
        raise HTTPException(status_code=403, detail="User is outside your management scope")


def _require_system_admin(manager):
    if not manager.is_system_admin:
        raise HTTPException(status_code=403, detail="Only the system administrator can manage all account preferences")


@router.get("/preferences/export")
async def export_all_preferences(include_secrets: bool = False, current: CurrentUser = Depends(require_admin)):
    _require_system_admin(_manager(current))
    return user_service.export_preferences(include_secrets=include_secrets)


@router.post("/preferences/import")
async def import_all_preferences(request: PreferencesImportRequest, current: CurrentUser = Depends(require_admin)):
    _require_system_admin(_manager(current))
    return {"status": "imported", "updated": user_service.import_preferences(request.backup)}


@router.delete("/preferences")
async def reset_all_preferences(current: CurrentUser = Depends(require_admin)):
    _require_system_admin(_manager(current))
    return {"status": "reset", "updated": user_service.reset_all_preferences()}


@router.get("/")
async def list_users(current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    users = user_service.list_users()
    visible = [user for user in users if user_service.can_manage(manager, user)]
    # Every admin needs to see their own immutable account details.
    if all(user.user_id != manager.user_id for user in visible):
        visible.append(manager)
    return {"users": [user.to_dict() for user in visible]}


@router.post("/")
async def create_user(request: UserCreateRequest, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    if not manager.is_system_admin:
        raise HTTPException(status_code=403, detail="Only the system administrator can create accounts")
    try:
        user = user_service.create_user(
            email=request.email,
            name=request.name,
            nickname=request.nickname,
            password=request.password,
            role=request.role,
            group=request.group,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "created", "user": user.to_dict()}


@router.put("/{user_id}")
async def update_user(user_id: str, request: UserUpdateRequest, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    target = _target_or_404(user_id)
    _require_target_access(manager, target)
    if target.is_system_admin:
        # The system admin is self-visible only; profile changes use /auth/me.
        raise HTTPException(status_code=403, detail="System administrator is protected")
    if not manager.is_system_admin:
        if request.role is not None or request.group is not None or request.managed_user_ids is not None or request.managed_groups is not None:
            raise HTTPException(status_code=403, detail="Only the system administrator can change access scope")
    try:
        user = user_service.update_user(
            user_id,
            name=request.name,
            nickname=request.nickname,
            role=request.role if manager.is_system_admin else None,
            status=request.status,
            password=request.password,
            group=request.group if manager.is_system_admin else None,
            managed_user_ids=request.managed_user_ids if manager.is_system_admin else None,
            managed_groups=request.managed_groups if manager.is_system_admin else None,
            registration_token_quota=request.registration_token_quota if manager.is_system_admin else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "updated", "user": user.to_dict()}


@router.delete("/{user_id}")
async def delete_user(user_id: str, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    target = _target_or_404(user_id)
    if not manager.is_system_admin:
        raise HTTPException(status_code=403, detail="Only the system administrator can delete accounts")
    if target.is_system_admin:
        raise HTTPException(status_code=403, detail="System administrator cannot be deleted")
    user_service.delete_user(user_id)
    return {"status": "deleted"}


@router.get("/tokens")
async def list_tokens(current: CurrentUser = Depends(require_admin)):
    return {"tokens": user_service.list_tokens(_manager(current))}


@router.post("/{user_id}/password-reset-tokens")
async def issue_password_reset_token(user_id: str, request: TokenIssueRequest, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    target = _target_or_404(user_id)
    _require_target_access(manager, target)
    if target.is_system_admin:
        raise HTTPException(status_code=403, detail="System administrator password cannot be reset this way")
    result = user_service.issue_password_reset_token(user_id, manager.user_id, request.expires_at)
    if not result:
        raise HTTPException(status_code=400, detail="A reset token can only be issued for an active account")
    return {"status": "issued", "token": result}


@router.post("/registration-tokens")
async def issue_registration_token(request: TokenIssueRequest, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    try:
        token = user_service.issue_registration_token(manager, request.expires_at)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"status": "issued", "token": token}


@router.post("/tokens/{token_id}/revoke")
async def revoke_token(token_id: str, current: CurrentUser = Depends(require_admin)):
    manager = _manager(current)
    matching = next((token for token in user_service.list_tokens(manager) if token.get("token_id") == token_id), None)
    if not matching:
        raise HTTPException(status_code=404, detail="Reset token not found")
    if not user_service.revoke_token(token_id, manager):
        raise HTTPException(status_code=400, detail="Reset token cannot be revoked")
    return {"status": "revoked"}
