"""Authentication and self-service account endpoints."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status

from ..core.auth import CurrentUser, get_current_user
from ..core.config import settings
from ..core.config_manager import config_manager
from ..core.security import create_access_token
from ..models.user import UserRole
from ..schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    NicknameUpdateRequest,
    PreferencesImportRequest,
    PreferencesUpdateRequest,
)
from ..services.user_service import user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_for(user) -> str:
    return create_access_token(
        {
            "sub": user.user_id,
            "email": user.email,
            "role": user.role.value,
        },
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    """Self-register a member account. The first user becomes admin."""
    allow_self_registration = bool(config_manager.load_section("global").get("allow_self_registration", True))
    if user_service.get_by_email(request.email):
        raise HTTPException(status_code=400, detail="email already exists")
    if not allow_self_registration and not user_service.consume_registration_token(request.registration_token):
        raise HTTPException(status_code=403, detail="A valid registration token is required")
    try:
        user = user_service.create_user(
            email=request.email,
            name=request.name,
            password=request.password,
            role=UserRole.MEMBER,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return AuthResponse(
        access_token=_token_for(user),
        user=user.to_dict(include_preference_secrets=True),
    )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    user = user_service.authenticate(request.email, request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return AuthResponse(
        access_token=_token_for(user),
        user=user.to_dict(include_preference_secrets=True),
    )


@router.get("/me")
async def me(current_user: CurrentUser = Depends(get_current_user)):
    user = user_service.get_by_id(current_user.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user.to_dict(include_preference_secrets=True)}


@router.patch("/me")
async def update_my_profile(
    request: NicknameUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    user = user_service.update_user(current_user.user_id, nickname=request.nickname)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user.to_dict(include_preference_secrets=True)}


@router.get("/me/preferences")
async def get_my_preferences(current_user: CurrentUser = Depends(get_current_user)):
    user = user_service.get_by_id(current_user.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"preferences": user.preferences}


@router.patch("/me/preferences")
async def update_my_preferences(request: PreferencesUpdateRequest, current_user: CurrentUser = Depends(get_current_user)):
    user = user_service.update_preferences(current_user.user_id, request.preferences)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "preferences": user.preferences,
        "user": user.to_dict(include_preference_secrets=True),
    }


@router.get("/me/preferences/export")
async def export_my_preferences(include_secrets: bool = False, current_user: CurrentUser = Depends(get_current_user)):
    return user_service.export_preferences([current_user.user_id], include_secrets)


@router.post("/me/preferences/import")
async def import_my_preferences(request: PreferencesImportRequest, current_user: CurrentUser = Depends(get_current_user)):
    count = user_service.import_preferences(request.backup, {current_user.user_id})
    return {"status": "imported", "updated": count, "preferences": user_service.get_by_id(current_user.user_id).preferences}


@router.delete("/me/preferences")
async def reset_my_preferences(current_user: CurrentUser = Depends(get_current_user)):
    user = user_service.reset_preferences(current_user.user_id)
    return {"status": "reset", "preferences": user.preferences}


@router.post("/password/forgot", response_model=ForgotPasswordResponse)
async def forgot_password(request: ForgotPasswordRequest):
    """Avoid account enumeration; reset keys are issued by an administrator."""
    return ForgotPasswordResponse(status="contact_administrator", reset_token=None)


@router.post("/password/reset")
async def reset_password(request: ResetPasswordRequest):
    if not user_service.reset_password(request.email, request.token, request.new_password):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    return {"status": "password_reset"}
