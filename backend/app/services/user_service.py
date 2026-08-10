"""File-backed user account service for the collaboration MVP."""

from __future__ import annotations

import json
import os
import secrets
import hashlib
import uuid
import re
import tempfile
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from typing import Optional

from ..core.config import settings
from ..core.security import hash_password, verify_password
from ..core.file_operation_queue import atomic_replace, file_operation_queue
from ..models.user import UserAccount, UserRole, UserStatus, default_preferences


def queued_account_file(operation):
    """Serialize one complete account-file transaction, including nested calls."""
    @wraps(operation)
    def wrapped(self, *args, **kwargs):
        with file_operation_queue.acquire(self.users_dir):
            return operation(self, *args, **kwargs)
    return wrapped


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
        users: dict[str, UserAccount] = {}
        needs_save = False
        for stored_key, data in raw.items():
            candidate = str(data.get("user_id") or stored_key)
            try:
                account_uuid = str(uuid.UUID(candidate))
            except (ValueError, AttributeError, TypeError):
                account_uuid = str(uuid.uuid4())
            normalized = {**data, "user_id": account_uuid}
            users[account_uuid] = UserAccount.from_dict(normalized)
            needs_save = needs_save or stored_key != account_uuid or data.get("user_id") != account_uuid
        # Existing installations predate the system-admin flag. Promote the
        # oldest administrator exactly once so there is always an account root.
        if users and not any(user.is_system_admin for user in users.values()):
            admins = sorted((user for user in users.values() if user.role == UserRole.ADMIN), key=lambda user: user.created_at)
            if admins:
                admins[0].is_system_admin = True
                needs_save = True
        if needs_save:
            self._save_users(users)
        return users

    def _save_users(self, users: dict[str, UserAccount]) -> None:
        self.users_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            user_id: user.to_dict(
                include_private=True,
                include_preference_secrets=True,
            )
            for user_id, user in users.items()
        }
        self._atomic_json_write(self.users_file, payload)

    def _load_resets(self) -> dict:
        if not self.reset_file.exists():
            return {}
        with self.reset_file.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _save_resets(self, resets: dict) -> None:
        self.users_dir.mkdir(parents=True, exist_ok=True)
        self._atomic_json_write(self.reset_file, resets)

    @staticmethod
    def _atomic_json_write(path: Path, payload: dict) -> None:
        descriptor, temporary_name = tempfile.mkstemp(dir=path.parent, prefix=path.stem, suffix=".tmp")
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(payload, file, ensure_ascii=False, indent=2)
            atomic_replace(temporary, path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    @queued_account_file
    def list_users(self) -> list[UserAccount]:
        users = self._load_users()
        return sorted(users.values(), key=lambda u: u.created_at)

    @queued_account_file
    def get_by_id(self, user_id: str) -> Optional[UserAccount]:
        return self._load_users().get(user_id)

    @queued_account_file
    def get_by_email(self, email: str) -> Optional[UserAccount]:
        normalized = email.lower().strip()
        for user in self._load_users().values():
            if user.email == normalized:
                return user
        return None

    @staticmethod
    def _validate_nickname(nickname: str) -> None:
        normalized = re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", nickname.casefold())
        reserved = {"admin", "administrator", "root", "superadmin", "systemadmin", "系统管理员", "管理员"}
        if normalized in reserved or normalized.startswith(("admin", "administrator", "root", "superadmin", "systemadmin")):
            raise ValueError("nickname is reserved for the system administrator")

    @queued_account_file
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
        display_name = nickname.strip() or name.strip() or username
        if users:
            self._validate_nickname(display_name)
        user = UserAccount(
            email=normalized,
            username=username,
            nickname=display_name,
            name=display_name,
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
        if not user.is_system_admin:
            # Every new account starts with a small image-generation trial.
            # Import lazily to keep account bootstrap independent of quota IO.
            from .image_quota_service import ImageQuotaService
            ImageQuotaService(str(self.data_dir)).set_rules(
                [user.user_id],
                [{"window": "total", "limit": 3}],
                reset_usage=True,
            )
        return user

    @queued_account_file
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

    @queued_account_file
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
        registration_token_quota: int | None = None,
    ) -> Optional[UserAccount]:
        users = self._load_users()
        user = users.get(user_id)
        if not user:
            return None
        next_nickname = nickname if nickname is not None else name
        if next_nickname is not None:
            candidate = next_nickname.strip() or user.username
            if user.is_system_admin and candidate != user.nickname:
                raise ValueError("system administrator nickname cannot be changed")
            self._validate_nickname(candidate) if not user.is_system_admin else None
            user.nickname = candidate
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
        if registration_token_quota is not None:
            user.registration_token_quota = max(0, registration_token_quota)
        user.updated_at = datetime.now(timezone.utc)
        users[user_id] = user
        self._save_users(users)
        return user

    @staticmethod
    def _sanitize_preferences(preferences: dict, existing: dict | None = None) -> dict:
        result = {**default_preferences(), **(existing or {})}
        theme = preferences.get("background_theme")
        if theme in {"light", "dark", "system"}:
            result["background_theme"] = theme
        accent = preferences.get("accent_color")
        if accent in {"clay", "sage", "mist", "mauve", "ochre", "custom"}:
            result["accent_color"] = accent
        custom_hsl = preferences.get("custom_accent_hsl")
        if isinstance(custom_hsl, str) and re.fullmatch(r"\d{1,3}\s+\d{1,3}%\s+\d{1,3}%", custom_hsl.strip()):
            hue, saturation, lightness = custom_hsl.strip().replace("%", "").split()
            if int(hue) <= 360 and int(saturation) <= 100 and int(lightness) <= 100:
                result["custom_accent_hsl"] = f"{int(hue)} {int(saturation)}% {int(lightness)}%"
        mode = preferences.get("ai_provider_mode")
        if mode in {"9router", "custom"}:
            result["ai_provider_mode"] = mode
        if isinstance(preferences.get("agent_yolo_mode"), bool):
            result["agent_yolo_mode"] = preferences["agent_yolo_mode"]
        protocol = preferences.get("custom_provider_protocol")
        if protocol in {"openai", "openai-chat", "openai-responses", "anthropic", "gemini"}:
            result["custom_provider_protocol"] = protocol
        provider_name = preferences.get("custom_provider_name")
        if isinstance(provider_name, str):
            result["custom_provider_name"] = provider_name.strip()[:180]
        models = preferences.get("custom_provider_models")
        if isinstance(models, dict):
            result["custom_provider_models"] = {
                tier: str(models.get(tier, "")).strip()[:512] for tier in ("tier_1", "tier_2", "tier_3")
            }
        endpoint = preferences.get("custom_provider_endpoint")
        if isinstance(endpoint, str):
            result["custom_provider_endpoint"] = endpoint.strip()[:2048]
        if isinstance(preferences.get("custom_provider_use_full_endpoint"), bool):
            result["custom_provider_use_full_endpoint"] = preferences["custom_provider_use_full_endpoint"]
        imagegen_mode = preferences.get("imagegen_mode")
        if imagegen_mode in {"default", "custom"}:
            result["imagegen_mode"] = imagegen_mode
        imagegen_endpoint = preferences.get("imagegen_endpoint")
        if isinstance(imagegen_endpoint, str):
            result["imagegen_endpoint"] = imagegen_endpoint.strip()[:2048]
        imagegen_api_key = preferences.get("imagegen_api_key")
        if isinstance(imagegen_api_key, str):
            result["imagegen_api_key"] = imagegen_api_key.strip()[:4096]
        imagegen_model = preferences.get("imagegen_model")
        if isinstance(imagegen_model, str):
            result["imagegen_model"] = imagegen_model.strip()[:512]
        api_key = preferences.get("custom_provider_api_key")
        if isinstance(api_key, str):
            result["custom_provider_api_key"] = api_key.strip()[:4096]
        return result

    @queued_account_file
    def update_preferences(self, user_id: str, preferences: dict) -> Optional[UserAccount]:
        users = self._load_users()
        user = users.get(user_id)
        if not user:
            return None
        user.preferences = self._sanitize_preferences(preferences, user.preferences)
        user.updated_at = datetime.now(timezone.utc)
        users[user_id] = user
        self._save_users(users)
        return user

    def reset_preferences(self, user_id: str) -> Optional[UserAccount]:
        return self.update_preferences(user_id, default_preferences())

    @queued_account_file
    def export_preferences(self, user_ids: list[str] | None = None, include_secrets: bool = False) -> dict:
        users = self._load_users()
        selected = user_ids or list(users)
        preferences = {}
        for user_id in selected:
            if user_id not in users:
                continue
            item = dict(users[user_id].preferences)
            if not include_secrets:
                item.pop("custom_provider_api_key", None)
            preferences[user_id] = item
        return {
            "format": "elseware-account-preferences",
            "version": 1,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "includes_secrets": include_secrets,
            "preferences": preferences,
        }

    @queued_account_file
    def import_preferences(self, payload: dict, allowed_user_ids: set[str] | None = None) -> int:
        entries = payload.get("preferences") if isinstance(payload, dict) else None
        if not isinstance(entries, dict):
            raise ValueError("invalid preference backup")
        users = self._load_users()
        updated = 0
        for user_id, preferences in entries.items():
            if user_id not in users or (allowed_user_ids is not None and user_id not in allowed_user_ids) or not isinstance(preferences, dict):
                continue
            users[user_id].preferences = self._sanitize_preferences(preferences, users[user_id].preferences)
            users[user_id].updated_at = datetime.now(timezone.utc)
            updated += 1
        self._save_users(users)
        return updated

    @queued_account_file
    def reset_all_preferences(self) -> int:
        users = self._load_users()
        for user in users.values():
            user.preferences = default_preferences()
            user.updated_at = datetime.now(timezone.utc)
        self._save_users(users)
        return len(users)

    @queued_account_file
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

    def _token_expiry(self, expires_at: datetime | None) -> datetime:
        expiry = expires_at or (datetime.now(timezone.utc) + timedelta(days=1))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            raise ValueError("token expiry must be in the future")
        return expiry

    def _new_token(self) -> str:
        alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
        return "".join(secrets.choice(alphabet) for _ in range(12))

    @queued_account_file
    def issue_password_reset_token(self, user_id: str, issued_by: str, expires_at: datetime | None = None) -> Optional[dict]:
        user = self.get_by_id(user_id)
        if not user or user.status != UserStatus.ACTIVE:
            return None
        token = self._new_token()
        token_id = str(uuid.uuid4())
        resets = self._load_resets()
        resets[token_id] = {
            "token_id": token_id,
            "user_id": user.user_id,
            "issued_by": issued_by,
            "token_type": "password_reset",
            "token_hash": hashlib.sha256(token.encode()).hexdigest(),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": self._token_expiry(expires_at).isoformat(),
            "used_at": None,
            "revoked_at": None,
        }
        self._save_resets(resets)
        return {**self._public_reset_record(resets[token_id]), "token": token}

    @queued_account_file
    def issue_registration_token(self, issuer: UserAccount, expires_at: datetime | None = None) -> dict:
        if issuer.role != UserRole.ADMIN:
            raise ValueError("administrator access required")
        if not issuer.is_system_admin and issuer.registration_token_quota <= 0:
            raise ValueError("registration token quota exhausted")
        token = self._new_token()
        token_id = str(uuid.uuid4())
        resets = self._load_resets()
        resets[token_id] = {
            "token_id": token_id,
            "token_type": "registration",
            "user_id": None,
            "issued_by": issuer.user_id,
            "token_hash": hashlib.sha256(token.encode()).hexdigest(),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": self._token_expiry(expires_at).isoformat(),
            "used_at": None,
            "revoked_at": None,
        }
        self._save_resets(resets)
        if not issuer.is_system_admin:
            self.update_user(issuer.user_id, registration_token_quota=issuer.registration_token_quota - 1)
        return {**self._public_reset_record(resets[token_id]), "token": token}

    def _public_reset_record(self, record: dict) -> dict:
        return {key: value for key, value in record.items() if key != "token_hash"}

    @queued_account_file
    def list_tokens(self, manager: UserAccount) -> list[dict]:
        users = self._load_users()
        records = []
        for record in self._load_resets().values():
            token_type = record.get("token_type", "password_reset")
            target = users.get(record.get("user_id"))
            visible = manager.is_system_admin or record.get("issued_by") == manager.user_id
            if token_type == "password_reset" and target:
                visible = visible or self.can_manage(manager, target)
            if visible:
                public = self._public_reset_record(record)
                public.setdefault("token_type", token_type)
                records.append(public)
        return sorted(records, key=lambda item: item.get("created_at", ""), reverse=True)

    def list_password_reset_tokens(self, manager: UserAccount) -> list[dict]:
        return self.list_tokens(manager)

    @queued_account_file
    def revoke_token(self, token_id: str, manager: UserAccount) -> bool:
        resets = self._load_resets()
        record = resets.get(token_id)
        if not record or record.get("used_at") or record.get("revoked_at"):
            return False
        target = self.get_by_id(record.get("user_id", "")) if record.get("user_id") else None
        if not (manager.is_system_admin or record.get("issued_by") == manager.user_id or (target and self.can_manage(manager, target))):
            return False
        record["revoked_at"] = datetime.now(timezone.utc).isoformat()
        resets[token_id] = record
        self._save_resets(resets)
        if record.get("token_type") == "registration":
            issuer = self.get_by_id(record.get("issued_by", ""))
            if issuer and not issuer.is_system_admin:
                self.update_user(issuer.user_id, registration_token_quota=issuer.registration_token_quota + 1)
        return True

    @queued_account_file
    def revoke_password_reset_token(self, token_id: str) -> bool:
        record = self._load_resets().get(token_id)
        issuer = self.get_by_id(record.get("issued_by", "")) if record else None
        return bool(issuer and self.revoke_token(token_id, issuer))

    @queued_account_file
    def consume_registration_token(self, token: str) -> bool:
        expected_hash = hashlib.sha256(self._normalize_reset_token(token).encode()).hexdigest()
        resets = self._load_resets()
        for token_id, record in resets.items():
            if record.get("token_type") != "registration" or record.get("token_hash") != expected_hash:
                continue
            if record.get("used_at") or record.get("revoked_at") or datetime.fromisoformat(record["expires_at"]) < datetime.now(timezone.utc):
                return False
            record["used_at"] = datetime.now(timezone.utc).isoformat()
            resets[token_id] = record
            self._save_resets(resets)
            return True
        return False

    @queued_account_file
    def reset_password(self, email: str, token: str, new_password: str) -> bool:
        user = self.get_by_email(email)
        if not user or user.status != UserStatus.ACTIVE:
            return False
        expected_hash = hashlib.sha256(self._normalize_reset_token(token).encode()).hexdigest()
        resets = self._load_resets()
        for token_id, record in resets.items():
            if record.get("token_type", "password_reset") != "password_reset" or record.get("user_id") != user.user_id or record.get("token_hash") != expected_hash:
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
