"""Authenticated system resource status for the application shell."""

from fastapi import APIRouter, Depends

from ..core.auth import CurrentUser, get_current_user
from ..services.system_monitor import system_monitor

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/resources")
async def get_resource_status(_: CurrentUser = Depends(get_current_user)):
    """Return resource pressure status and current CPU, memory, and disk data."""
    return system_monitor.snapshot()
