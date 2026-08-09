"""Administrator endpoints for account image-generation quotas."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.auth import CurrentUser, get_current_user, require_admin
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


class QuotaApplicationCreate(BaseModel):
    requested_amount: int = Field(ge=1, le=1_000_000)


class QuotaApplicationReview(BaseModel):
    approved: bool
    approved_amount: int | None = Field(default=None, ge=1, le=1_000_000)


def _manageable(current: CurrentUser):
    manager = user_service.get_by_id(current.user_id)
    return manager, {user.user_id for user in user_service.list_users() if manager and user_service.can_manage(manager, user)} | ({manager.user_id} if manager else set())


@router.get("")
async def list_quotas(current: CurrentUser = Depends(require_admin)):
    _, user_ids = _manageable(current)
    return {"quotas": [image_quota_service.status(user_id) for user_id in sorted(user_ids)]}


@router.get("/me")
async def my_quota(current: CurrentUser = Depends(get_current_user)):
    applications = image_quota_service.applications({current.user_id})
    pending = next((item for item in applications if item.get("status") == "pending"), None)
    return {"quota": image_quota_service.status(current.user_id), "pending_application": pending}


@router.post("/applications", status_code=201)
async def apply_for_quota(request: QuotaApplicationCreate, current: CurrentUser = Depends(get_current_user)):
    try:
        return {"application": image_quota_service.apply(current.user_id, request.requested_amount)}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/applications")
async def list_applications(current: CurrentUser = Depends(require_admin)):
    _, allowed = _manageable(current)
    return {"applications": image_quota_service.applications(allowed)}


@router.post("/applications/{application_id}/review")
async def review_application(application_id: str, request: QuotaApplicationReview, current: CurrentUser = Depends(require_admin)):
    _, allowed = _manageable(current)
    application = next((item for item in image_quota_service.applications(allowed) if item.get("application_id") == application_id), None)
    if not application:
        raise HTTPException(status_code=404, detail="Quota application not found")
    try:
        reviewed = image_quota_service.review(application_id, current.user_id, request.approved, request.approved_amount)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not reviewed:
        raise HTTPException(status_code=409, detail="Quota application was already reviewed")
    return {"application": reviewed, "quota": image_quota_service.status(reviewed["user_id"])}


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
