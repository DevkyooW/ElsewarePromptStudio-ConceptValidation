"""
Elseware Prompt Studio - Onboarding API
REST endpoints for first-run setup wizard.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from ..core.onboard_manager import onboard_manager
from ..models.user import UserRole
from ..services.user_service import user_service

router = APIRouter(prefix="/api/onboard", tags=["onboard"])


class StepCompleteRequest(BaseModel):
    """Request body for completing an onboarding step."""

    data: dict = {}


class AdminCreateRequest(BaseModel):
    """Request body for creating admin account."""

    email: str
    password: str
    name: str = "Admin"


# ==================== Status ====================


@router.get("/status")
async def get_onboard_status():
    """Get current onboarding status."""
    return onboard_manager.get_status()


@router.get("/check")
async def check_onboard_needed():
    """Check if onboarding is needed (for startup redirect)."""
    return {"onboarded": onboard_manager.is_onboarded()}


# ==================== Steps ====================


@router.get("/steps")
async def get_steps():
    """Get all onboarding steps with their status."""
    status = onboard_manager.get_status()
    return {
        "steps": status["steps"],
        "completed_steps": status["completed_steps"],
        "current_step": status["current_step"],
    }


@router.post("/step/{step_id}")
async def complete_step(step_id: str, request: StepCompleteRequest):
    """
    Complete an onboarding step.
    Validates and saves config data for the step.
    """
    try:
        result = onboard_manager.complete_step(step_id, request.data)
        if result.get("status") == "error":
            raise HTTPException(
                status_code=422,
                detail={"message": "Validation failed", "errors": result["errors"]},
            )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== Preflight ====================


@router.post("/preflight")
async def run_preflight():
    """
    Run preflight checks.
    Verifies database, Redis, AI API, and storage connectivity.
    """
    result = await onboard_manager.run_preflight()
    return {
        "database": result.database,
        "redis": result.redis,
        "ai_api": result.ai_api,
        "storage": result.storage,
        "errors": result.errors,
        "all_passed": all([result.database, result.redis, result.storage]),
    }


# ==================== Admin Account ====================


@router.post("/admin")
async def create_admin(request: AdminCreateRequest):
    """
    Create the first admin account.
    Only works during onboarding (before completion).
    """
    if onboard_manager.is_onboarded():
        raise HTTPException(
            status_code=400,
            detail="Onboarding already completed. Use normal user creation.",
        )

    try:
        user = user_service.get_by_email(request.email)
        if user:
            user = user_service.update_user(
                user.user_id,
                name=request.name,
                role=UserRole.ADMIN,
                password=request.password,
                # The first setup account is the protected account root.
                # Existing installs are migrated by UserService on load.
            )
        else:
            user = user_service.create_user(
                email=request.email,
                name=request.name,
                password=request.password,
                role=UserRole.ADMIN,
                is_system_admin=True,
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    result = onboard_manager.complete_step("admin", {
        "email": request.email,
        "name": request.name,
    })

    return {
        "status": "admin_created",
        "email": request.email,
        "user": user.to_dict() if user else None,
        "step_result": result,
    }


# ==================== Finalize ====================


@router.post("/complete")
async def complete_onboard():
    """Finalize onboarding and mark as complete."""
    status = onboard_manager.get_status()

    # Check all required steps are completed
    required_steps = [
        step.id for step in onboard_manager.STEPS if step.required
    ]
    completed = set(status["completed_steps"])
    missing = [s for s in required_steps if s not in completed]

    if missing:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Not all required steps completed",
                "missing": missing,
            },
        )

    return onboard_manager.finalize()


@router.post("/reset")
async def reset_onboard():
    """Reset onboarding state (for re-running wizard)."""
    return onboard_manager.reset()
