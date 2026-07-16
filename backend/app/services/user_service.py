"""File-backed user account service for the collaboration MVP."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from ..core.config import settings
from ..core.security import hash_password, verify_password
from ..models.user import UserAccount, UserRole, UserStatus


class UserService:
    def __init__(self, data_dir: str | None = None):
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self.users_dir = self.data_dir / "users"
        self.users_file = self.users_dir / "users.json"
        self.reset_file = self.users_dir / "password-resets.json"

    def _load_users(self) -> dict[str, UserAccount]:
        if not self.users_file.exists():
            return {}
        with self.users_file.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        return {
            user_id: UserAccount.from_dict(data)
            for user_id, data in raw.items()
        }

    def _save_users(self, users: dict[str, UserAccount]) -> None:
        self.users_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            user_id: user.to_dict(include_private=True)
            for user_id, user in users.items()
        }
        with self.users_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def _load_resets(self) -> dict:
        if not self.reset_file.exists():
            return {}
        with self.reset_file.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _save_resets(self, resets: dict) -> None:
        self.users_dir.mkdir(parents=True, exist_ok=True)
        with self.reset_file.open("w", encoding="utf-8") as f:
            json.dump(resets, f, ensure_ascii=False, indent=2)

    def list_users(self) -> list[UserAccount]:
        users = self._load_users()
        return sorted(users.values(), key=lambda u: u.created_at)

    def get_by_id(self, user_id: str) -> Optional[UserAccount]:
        return self._load_users().get(user_id)

    def get_by_email(self, email: str) -> Optional[UserAccount]:
        normalized = email.lower().strip()
        for user in self._load_users().values():
            if user.email == normalized:
                return user
        return None

    def create_user(
        self,
        *,
        email: str,
        name: str,
        password: str,
        nickname: str = "",
        role: UserRole = UserRole.MEMBER,
        status: UserStatus = UserStatus.ACTIVE,
    ) -> UserAccount:
        users = self._load_users()
        normalized = email.lower().strip()
        if not normalized:
            raise ValueError("email is required")
        if len(password) < 8:
            raise ValueError("password must be at least 8 characters")
        if any(user.email == normalized for user in users.values()):
            raise ValueError("email already exists")

        base_username = normalized.split("@", 1)[0] or "user"
        username = base_username
        suffix = 2
        existing_usernames = {user.username for user in users.values()}
        while username in existing_usernames:
            username = f"{base_username}{suffix}"
            suffix += 1

        if not users:
            role = UserRole.ADMIN

        now = datetime.now(timezone.utc)
        user = UserAccount(
            email=normalized,
            username=username,
            nickname=nickname.strip() or name.strip() or username,
            name=nickname.strip() or name.strip() or username,
            password_hash=hash_password(password),
            role=role,
            status=status,
            created_at=now,
            updated_at=now,
        )
        users[user.user_id] = user
        self._save_users(users)
        return user

    def authenticate(self, email: str, password: str) -> Optional[UserAccount]:
        users = self._load_users()
        normalized = email.lower().strip()
        for user in users.values():
            if user.email != normalized:
                continue
            if user.status != UserStatus.ACTIVE:
                return None
            if not verify_password(password, user.password_hash):
                return None
            user.last_login_at = datetime.now(timezone.utc)
            user.updated_at = user.last_login_at
            users[user.user_id] = user
            self._save_users(users)
            return user
        return None

    def update_user(
        self,
        user_id: str,
        *,
        name: str | None = None,
        nickname: str | None = None,
        role: UserRole | None = None,
        status: UserStatus | None = None,
        password: str | None = None,
    ) -> Optional[UserAccount]:
        users = self._load_users()
        user = users.get(user_id)
        if not user:
            return None
        next_nickname = nickname if nickname is not None else name
        if next_nickname is not None:
            user.nickname = next_nickname.strip() or user.username
            user.name = user.nickname
        if role is not None:
            user.role = role
        if status is not None:
            user.status = status
        if password is not None:
            if len(password) < 8:
                raise ValueError("password must be at least 8 characters")
            user.password_hash = hash_password(password)
        user.updated_at = datetime.now(timezone.utc)
        users[user_id] = user
        self._save_users(users)
        return user

    def create_password_reset(self, email: str) -> Optional[str]:
        user = self.get_by_email(email)
        if not user or user.status != UserStatus.ACTIVE:
            return None

        resets = self._load_resets()
        token = secrets.token_urlsafe(32)
        resets[token] = {
            "user_id": user.user_id,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "used": False,
        }
        self._save_resets(resets)
        return token

    def reset_password(self, token: str, new_password: str) -> bool:
        resets = self._load_resets()
        record = resets.get(token)
        if not record or record.get("used"):
            return False
        expires_at = datetime.fromisoformat(record["expires_at"])
        if expires_at < datetime.now(timezone.utc):
            return False

        updated = self.update_user(record["user_id"], password=new_password)
        if not updated:
            return False
        record["used"] = True
        resets[token] = record
        self._save_resets(resets)
        return True


user_service = UserService()
