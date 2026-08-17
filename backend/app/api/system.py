"""Authenticated system resource status for the application shell."""

from fastapi import APIRouter, Depends

from ..core.auth import CurrentUser, get_current_user
from ..services.system_monitor import system_monitor
from ..core.config import settings
from ..services.llm_usage_service import llm_usage_service

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/info")
async def get_system_info(_: CurrentUser = Depends(get_current_user)):
    """Return display metadata sourced from the single global configuration."""
    return {"name": settings.APP_NAME, "version": settings.APP_VERSION}


@router.get("/usage/llm")
async def get_my_llm_usage(period: str = "total", current_user: CurrentUser = Depends(get_current_user)):
    if period not in {"total", "day", "week", "month"}:
        period = "total"
    return llm_usage_service.summary(current_user.user_id, period)


@router.get("/resources")
async def get_resource_status(_: CurrentUser = Depends(get_current_user)):
    """Return resource pressure status and current CPU, memory, and disk data."""
    return system_monitor.snapshot()
