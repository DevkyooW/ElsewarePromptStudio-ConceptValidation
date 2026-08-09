"""Administrator endpoints for account image-generation quotas."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.auth import CurrentUser, require_admin
from ..services.image_quota_service import image_quota_service
from ..services.user_service import user_service

router = APIRouter(prefix="/api/image-quotas", tags=["image-quotas"])


class QuotaRule(BaseModel):
    window: Literal["five_hour", "day", "week", "month", "total"]
    limit: int = Field(ge=1, le=1_000_000)


class QuotaUpdate(BaseModel):
    user_ids: list[str] = Field(min_length=1)
    rules: list[QuotaRule] = Field(max_length=5)
    reset_usage: bool = False


def _manageable(current: CurrentUser):
    manager = user_service.get_by_id(current.user_id)
    return manager, {user.user_id for user in user_service.list_users() if manager and user_service.can_manage(manager, user)} | ({manager.user_id} if manager else set())


@router.get("")
async def list_quotas(current: CurrentUser = Depends(require_admin)):
    _, user_ids = _manageable(current)
    return {"quotas": [image_quota_service.status(user_id) for user_id in sorted(user_ids)]}


@router.put("")
async def update_quotas(request: QuotaUpdate, current: CurrentUser = Depends(require_admin)):
    _, allowed = _manageable(current)
    unknown = set(request.user_ids) - allowed
    if unknown:
        raise HTTPException(status_code=403, detail="One or more accounts are outside your management scope")
    try:
        statuses = image_quota_service.set_rules(request.user_ids, [rule.model_dump() for rule in request.rules], request.reset_usage)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"quotas": statuses}
