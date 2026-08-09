"""
Elseware Prompt Studio - Onboarding API
REST endpoints for first-run setup wizard.
"""

import re
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from ..core.config import settings
from ..core.config_manager import config_manager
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


def _mask_url_password(url: str) -> str:
    """Hide credentials so prefill values never leak secrets to the wizard."""
    return re.sub(r"(?<=//)([^:/@]*):([^@]+)@", r"\1:****@", url or "")


@router.get("/defaults")
async def get_onboard_defaults():
    """Current effective values so the wizard prefills deployment reality,
    not localhost development guesses. Passwords are masked."""
    ai_section = config_manager.load_section("ai")
    connection = ai_section.get("model_connection") or ai_section.get("router", {})
    endpoint = connection.get("endpoint", "")
    if connection.get("mode", "9router") == "9router" and settings.ROUTER_ENDPOINT:
        # Show the deployment-effective endpoint, not the yaml default.
        endpoint = settings.ROUTER_ENDPOINT
    cors = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else []
    return {
        "database_url": _mask_url_password(settings.DATABASE_URL),
        "redis_url": _mask_url_password(settings.REDIS_URL),
        "cors_origins": cors,
        "model_connection": {
            "mode": connection.get("mode", "9router"),
            "protocol": connection.get("protocol", "openai"),
            "endpoint": endpoint,
            "api_key_set": bool(connection.get("api_key")),
        },
        "data_dir": settings.DATA_DIR,
        "assets_dir": settings.ASSETS_DIR,
    }


def _restore_masked_secret(value: str, current: str) -> str:
    """Put the existing password back when the wizard echoes a masked URL."""
    if "****" not in value:
        return value
    match = re.search(r"(?<=//)([^:/@]*):([^@]+)@", current or "")
    if not match:
        return value.replace(":****@", ":@")
    return value.replace("****", match.group(2), 1)


@router.post("/step/{step_id}")
async def complete_step(step_id: str, request: StepCompleteRequest):
    """
    Complete an onboarding step.
    Validates and saves config data for the step.
    """
    data = request.data
    if step_id == "security":
        jwt_block = data.get("jwt") if isinstance(data, dict) else None
        if isinstance(jwt_block, dict) and not jwt_block.get("secret_key"):
            # Never let the wizard carry the secret; generate a strong one here.
            jwt_block["secret_key"] = secrets.token_urlsafe(64)
    if step_id == "database" and isinstance(data.get("url"), str):
        current = config_manager.load_section("database").get("url", "")
        data["url"] = _restore_masked_secret(data["url"], settings.DATABASE_URL or current)
    if step_id == "redis" and isinstance(data.get("url"), str):
        current = config_manager.load_section("redis").get("url", "")
        data["url"] = _restore_masked_secret(data["url"], settings.REDIS_URL or current)
    try:
        result = onboard_manager.complete_step(step_id, data)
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
