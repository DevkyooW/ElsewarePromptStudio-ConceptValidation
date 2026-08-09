"""
Elseware Prompt Studio - Authentication Dependencies
FastAPI dependency injection for JWT auth and RBAC.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..models.user import UserRole, UserStatus
from .security import verify_token

# HTTP Bearer token extractor
security_scheme = HTTPBearer()


class CurrentUser:
    """
    Represents the authenticated user from JWT payload.
    Used as a dependency in protected endpoints.
    """

    def __init__(self, user_id: str, email: str, role: UserRole):
        self.user_id = user_id
        self.email = email
        self.role = role

    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    def can_edit(self) -> bool:
        return self.role in (UserRole.ADMIN, UserRole.MEMBER)

    def can_view(self) -> bool:
        return True  # All authenticated users can view


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
) -> CurrentUser:
    """
    FastAPI dependency: Extract and validate current user from JWT.

    Usage:
        @app.get("/protected")
        async def protected(user: CurrentUser = Depends(get_current_user)):
            return {"user": user.email}
    """
    token = credentials.credentials
    payload = verify_token(token, expected_type="access")

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identifier",
        )

    # Never authorize from a potentially stale role embedded in a long-lived
    # token. Account role/status changes must take effect immediately.
    from ..services.user_service import user_service

    account = user_service.get_by_id(user_id)
    if account is None or account.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is unavailable")
    return CurrentUser(user_id=account.user_id, email=account.email, role=account.role)


async def require_admin(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """Dependency: Require admin role."""
    if not user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user


async def require_editor(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """Dependency: Require editor or admin role."""
    if not user.can_edit():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Member access required",
        )
    return user
