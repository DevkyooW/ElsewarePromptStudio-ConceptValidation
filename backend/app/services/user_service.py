"""File-backed user account service for the collaboration MVP."""

from __future__ import annotations

import json
import secrets
import hashlib
import uuid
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
        users = {
            user_id: UserAccount.from_dict(data)
            for user_id, data in raw.items()
        }
        # Existing installations predate the system-admin flag. Promote the
        # oldest administrator exactly once so there is always an account root.
        if users and not any(user.is_system_admin for user in users.values()):
            admins = sorted((user for user in users.values() if user.role == UserRole.ADMIN), key=lambda user: user.created_at)
            if admins:
                admins[0].is_system_admin = True
                self._save_users(users)
        return users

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
        group: str = "",
        is_system_admin: bool = False,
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
            is_system_admin = True

        now = datetime.now(timezone.utc)
        user = UserAccount(
            email=normalized,
            username=username,
            nickname=nickname.strip() or name.strip() or username,
            name=nickname.strip() or name.strip() or username,
            password_hash=hash_password(password),
            role=role,
            status=status,
            is_system_admin=is_system_admin,
            group=group.strip(),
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
        group: str | None = None,
        managed_user_ids: list[str] | None = None,
        managed_groups: list[str] | None = None,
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
        if group is not None:
            user.group = group.strip()
        if managed_user_ids is not None:
            user.managed_user_ids = sorted(set(managed_user_ids))
        if managed_groups is not None:
            user.managed_groups = sorted(set(item.strip() for item in managed_groups if item.strip()))
        user.updated_at = datetime.now(timezone.utc)
        users[user_id] = user
        self._save_users(users)
        return user

    def delete_user(self, user_id: str) -> bool:
        users = self._load_users()
        if user_id not in users:
            return False
        del users[user_id]
        self._save_users(users)
        return True

    @staticmethod
    def _normalize_reset_token(token: str) -> str:
        return token.strip().upper()

    def can_manage(self, manager: UserAccount, target: UserAccount) -> bool:
        if manager.is_system_admin:
            return not target.is_system_admin or target.user_id == manager.user_id
        if manager.role != UserRole.ADMIN or target.is_system_admin or target.role == UserRole.ADMIN:
            return False
        return target.user_id in manager.managed_user_ids or (target.group and target.group in manager.managed_groups)

    def issue_password_reset_token(self, user_id: str, issued_by: str, expires_hours: int = 24) -> Optional[dict]:
        user = self.get_by_id(user_id)
        if not user or user.status != UserStatus.ACTIVE:
            return None
        # No ambiguous characters: easy to transcribe, case-insensitive, and
        # backed by secrets rather than a predictable counter.
        alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
        token = "".join(secrets.choice(alphabet) for _ in range(12))
        token_id = str(uuid.uuid4())
        resets = self._load_resets()
        resets[token_id] = {
            "token_id": token_id,
            "user_id": user.user_id,
            "issued_by": issued_by,
            "token_hash": hashlib.sha256(token.encode()).hexdigest(),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=expires_hours)).isoformat(),
            "used_at": None,
            "revoked_at": None,
        }
        self._save_resets(resets)
        return {**self._public_reset_record(resets[token_id]), "token": token}

    def _public_reset_record(self, record: dict) -> dict:
        return {key: value for key, value in record.items() if key != "token_hash"}

    def list_password_reset_tokens(self, manager: UserAccount) -> list[dict]:
        users = self._load_users()
        records = []
        for record in self._load_resets().values():
            target = users.get(record.get("user_id"))
            if target and self.can_manage(manager, target):
                records.append(self._public_reset_record(record))
        return sorted(records, key=lambda item: item.get("created_at", ""), reverse=True)

    def revoke_password_reset_token(self, token_id: str) -> bool:
        resets = self._load_resets()
        record = resets.get(token_id)
        if not record or record.get("used_at") or record.get("revoked_at"):
            return False
        record["revoked_at"] = datetime.now(timezone.utc).isoformat()
        resets[token_id] = record
        self._save_resets(resets)
        return True

    def reset_password(self, email: str, token: str, new_password: str) -> bool:
        user = self.get_by_email(email)
        if not user or user.status != UserStatus.ACTIVE:
            return False
        expected_hash = hashlib.sha256(self._normalize_reset_token(token).encode()).hexdigest()
        resets = self._load_resets()
        for token_id, record in resets.items():
            if record.get("user_id") != user.user_id or record.get("token_hash") != expected_hash:
                continue
            if record.get("used_at") or record.get("revoked_at"):
                return False
            if datetime.fromisoformat(record["expires_at"]) < datetime.now(timezone.utc):
                return False
            updated = self.update_user(user.user_id, password=new_password)
            if not updated:
                return False
            record["used_at"] = datetime.now(timezone.utc).isoformat()
            resets[token_id] = record
            self._save_resets(resets)
            return True
        return False


user_service = UserService()
