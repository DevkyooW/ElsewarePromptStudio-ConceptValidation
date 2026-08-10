"""User and membership data models for file-backed MVP storage."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import uuid


def default_preferences() -> dict:
    """Non-sensitive presentation and provider-selection preferences."""
    return {
        "background_theme": "system",
        "accent_color": "clay",
        "custom_accent_hsl": "8 82% 52%",
        "ai_provider_mode": "9router",
        "custom_provider_protocol": "openai",
        "custom_provider_endpoint": "",
        "custom_provider_use_full_endpoint": False,
        "custom_provider_api_key": "",
        "custom_provider_name": "Personal LLM provider",
        "custom_provider_models": {"tier_1": "", "tier_2": "", "tier_3": ""},
        "agent_yolo_mode": False,
        "imagegen_mode": "default",
        "imagegen_endpoint": "",
        "imagegen_api_key": "",
        "imagegen_model": "",
    }


class UserRole(str, Enum):
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class UserStatus(str, Enum):
    ACTIVE = "active"
    INVITED = "invited"
    DISABLED = "disabled"


@dataclass
class UserAccount:
    user_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    email: str = ""
    username: str = ""
    nickname: str = ""
    name: str = ""
    password_hash: str = ""
    role: UserRole = UserRole.MEMBER
    status: UserStatus = UserStatus.ACTIVE
    # The first administrator is the account-root and is never manageable.
    is_system_admin: bool = False
    group: str = ""
    managed_user_ids: list[str] = field(default_factory=list)
    managed_groups: list[str] = field(default_factory=list)
    registration_token_quota: int = 0
    preferences: dict = field(default_factory=default_preferences)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: datetime | None = None

    def to_dict(
        self,
        include_private: bool = False,
        include_preference_secrets: bool = False,
    ) -> dict:
        preferences = dict(self.preferences)
        if not include_preference_secrets:
            preferences.pop("custom_provider_api_key", None)

        data = {
            "user_id": self.user_id,
            "email": self.email,
            "username": self.username,
            "nickname": self.nickname,
            "name": self.nickname,
            "role": self.role.value,
            "status": self.status.value,
            "is_system_admin": self.is_system_admin,
            "group": self.group,
            "managed_user_ids": self.managed_user_ids,
            "managed_groups": self.managed_groups,
            "registration_token_quota": self.registration_token_quota,
            "preferences": preferences,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_login_at": self.last_login_at.isoformat()
            if self.last_login_at
            else None,
        }
        if include_private:
            data["password_hash"] = self.password_hash
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "UserAccount":
        return cls(
            user_id=data.get("user_id") or str(uuid.uuid4()),
            email=data.get("email", "").lower(),
            username=data.get("username") or data.get("email", "").split("@")[0],
            nickname=data.get("nickname") or data.get("name") or data.get("username") or data.get("email", "").split("@")[0],
            name=data.get("nickname") or data.get("name") or data.get("username") or data.get("email", "").split("@")[0],
            password_hash=data.get("password_hash", ""),
            role=UserRole(data.get("role", UserRole.MEMBER.value)),
            status=UserStatus(data.get("status", UserStatus.ACTIVE.value)),
            is_system_admin=bool(data.get("is_system_admin", False)),
            group=data.get("group", ""),
            managed_user_ids=list(data.get("managed_user_ids", [])),
            managed_groups=list(data.get("managed_groups", [])),
            registration_token_quota=max(0, int(data.get("registration_token_quota", 0))),
            preferences={**default_preferences(), **(data.get("preferences") or {})},
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(timezone.utc),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else datetime.now(timezone.utc),
            last_login_at=datetime.fromisoformat(data["last_login_at"])
            if data.get("last_login_at")
            else None,
        )
