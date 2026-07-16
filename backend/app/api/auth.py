"""Authentication and self-service account endpoints."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status

from ..core.auth import CurrentUser, get_current_user
from ..core.config import settings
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
    try:
        user = user_service.create_user(
            email=request.email,
            name=request.name,
            password=request.password,
            role=UserRole.MEMBER,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return AuthResponse(access_token=_token_for(user), user=user.to_dict())


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    user = user_service.authenticate(request.email, request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return AuthResponse(access_token=_token_for(user), user=user.to_dict())


@router.get("/me")
async def me(current_user: CurrentUser = Depends(get_current_user)):
    user = user_service.get_by_id(current_user.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user.to_dict()}


@router.patch("/me")
async def update_my_profile(
    request: NicknameUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    user = user_service.update_user(current_user.user_id, nickname=request.nickname)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user.to_dict()}


@router.post("/password/forgot", response_model=ForgotPasswordResponse)
async def forgot_password(request: ForgotPasswordRequest):
    """
    Create a password reset token.

    In production this token should be emailed by a mail provider. For the
    local/offline MVP it is returned only when a matching account exists.
    """
    token = user_service.create_password_reset(request.email)
    return ForgotPasswordResponse(status="ok", reset_token=token)


@router.post("/password/reset")
async def reset_password(request: ResetPasswordRequest):
    if not user_service.reset_password(request.token, request.new_password):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    return {"status": "password_reset"}
