"""
Elseware Prompt Studio - Core Module
Configuration, security, authentication, and middleware.
"""

from .config import settings
from .security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)
from .auth import (
    CurrentUser,
    UserRole,
    get_current_user,
    require_admin,
    require_editor,
)

__all__ = [
    "settings",
    "create_access_token",
    "create_refresh_token",
    "hash_password",
    "verify_password",
    "verify_token",
    "CurrentUser",
    "UserRole",
    "get_current_user",
    "require_admin",
    "require_editor",
]
