"""Account-level image generation quotas with atomic reservations."""
from __future__ import annotations

import json
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ..core.config import settings

WINDOWS = ("five_hour", "day", "week", "month", "total")
BUSINESS_TZ = ZoneInfo("Asia/Shanghai")


class ImageQuotaExceeded(ValueError):
    def __init__(self, status: dict[str, Any]):
        self.status = status
        exhausted = [item["window"] for item in status["rules"] if item["remaining"] <= 0]
        super().__init__(f"Image generation quota exhausted: {', '.join(exhausted)}")


class ImageQuotaService:
    def __init__(self, data_dir: str | None = None) -> None:
        self.path = Path(data_dir or settings.DATA_DIR) / "image-quotas" / "quotas.json"
        self.lock_path = self.path.with_suffix(".lock")
        self._lock = threading.RLock()

    @contextmanager
    def _guard(self):
        """Serialize quota check/reserve across threads and API worker processes."""
        with self._lock:
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            with self.lock_path.open("a+b") as lock_file:
                if os.name == "nt":
                    import msvcrt
                    if lock_file.tell() == 0:
                        lock_file.write(b"0")
                        lock_file.flush()
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    if os.name == "nt":
                        lock_file.seek(0)
                        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {"rules": {}, "usage": {}}
        except (OSError, ValueError):
            return {"rules": {}, "usage": {}}

    def _save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    @staticmethod
    def normalize_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: dict[str, dict[str, Any]] = {}
        for rule in rules:
            window = str(rule.get("window", ""))
            limit = int(rule.get("limit", 0))
            if window not in WINDOWS or limit < 1:
                raise ValueError("Each quota rule requires a valid window and a positive limit")
            normalized[window] = {"window": window, "limit": limit}
        return [normalized[window] for window in WINDOWS if window in normalized]

    @staticmethod
    def _start(window: str, now: datetime) -> datetime | None:
        local = now.astimezone(BUSINESS_TZ)
        if window == "five_hour":
            return now - timedelta(hours=5)
        if window == "day":
            return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        if window == "week":
            return (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        if window == "month":
            return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        return None

    def _status(self, data: dict[str, Any], user_id: str, now: datetime) -> dict[str, Any]:
        rules = data.get("rules", {}).get(user_id, [])
        usage = data.get("usage", {}).get(user_id, {"total": 0, "events": []})
        events = usage.get("events", [])
        results = []
        for rule in rules:
            start = self._start(rule["window"], now)
            used = int(usage.get("total", 0)) if start is None else sum(int(event.get("amount", 0)) for event in events if datetime.fromisoformat(event["at"]) >= start)
            results.append({**rule, "used": used, "remaining": max(0, int(rule["limit"]) - used)})
        return {"user_id": user_id, "unlimited": not results, "rules": results, "allowed": all(item["remaining"] > 0 for item in results)}

    def status(self, user_id: str) -> dict[str, Any]:
        with self._guard():
            return self._status(self._load(), user_id, datetime.now(timezone.utc))

    def set_rules(self, user_ids: list[str], rules: list[dict[str, Any]], reset_usage: bool = False) -> list[dict[str, Any]]:
        normalized = self.normalize_rules(rules)
        with self._guard():
            data = self._load()
            data.setdefault("rules", {})
            data.setdefault("usage", {})
            for user_id in sorted(set(user_ids)):
                data["rules"][user_id] = normalized
                if reset_usage:
                    data["usage"].pop(user_id, None)
            self._save(data)
            now = datetime.now(timezone.utc)
            return [self._status(data, user_id, now) for user_id in sorted(set(user_ids))]

    def reserve(self, user_id: str, amount: int) -> str:
        amount = max(1, int(amount))
        with self._guard():
            data = self._load()
            now = datetime.now(timezone.utc)
            status = self._status(data, user_id, now)
            if any(item["remaining"] < amount for item in status["rules"]):
                raise ImageQuotaExceeded(status)
            reservation_id = str(uuid.uuid4())
            usage = data.setdefault("usage", {}).setdefault(user_id, {"total": 0, "events": []})
            usage["total"] = int(usage.get("total", 0)) + amount
            usage.setdefault("events", []).append({"reservation_id": reservation_id, "amount": amount, "at": now.isoformat()})
            cutoff = now - timedelta(days=35)
            usage["events"] = [event for event in usage["events"] if datetime.fromisoformat(event["at"]) >= cutoff]
            self._save(data)
            return reservation_id

    def release(self, user_id: str, reservation_id: str) -> None:
        with self._guard():
            data = self._load()
            usage = data.get("usage", {}).get(user_id)
            if not usage:
                return
            removed = [event for event in usage.get("events", []) if event.get("reservation_id") == reservation_id]
            if not removed:
                return
            usage["events"] = [event for event in usage["events"] if event.get("reservation_id") != reservation_id]
            usage["total"] = max(0, int(usage.get("total", 0)) - sum(int(event.get("amount", 0)) for event in removed))
            self._save(data)


image_quota_service = ImageQuotaService()
