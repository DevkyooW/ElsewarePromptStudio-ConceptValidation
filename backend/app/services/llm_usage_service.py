"""Per-account LLM token usage ledger and dashboard aggregation."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock

from ..core.config import settings


class LlmUsageService:
    def __init__(self, data_dir: str | None = None):
        self.path = Path(data_dir or settings.DATA_DIR) / "llm-usage.json"
        self._lock = RLock()

    def _load(self) -> list[dict]:
        if not self.path.exists(): return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (ValueError, OSError): return []

    def record(self, user_id: str, model: str, input_tokens: int = 0, output_tokens: int = 0) -> None:
        if not user_id: return
        with self._lock:
            events = self._load()
            events.append({"user_id": user_id, "model": model, "input_tokens": max(0, int(input_tokens)),
                           "output_tokens": max(0, int(output_tokens)), "at": datetime.now(timezone.utc).isoformat()})
            cutoff = datetime.now(timezone.utc) - timedelta(days=370)
            events = [item for item in events if datetime.fromisoformat(item["at"]) >= cutoff]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.path)

    def summary(self, user_id: str, period: str) -> dict:
        now = datetime.now(timezone.utc)
        starts = {"day": now - timedelta(days=1), "week": now - timedelta(days=7), "month": now - timedelta(days=30), "total": None}
        start = starts.get(period, starts["total"])
        with self._lock:
            events = [e for e in self._load() if e.get("user_id") == user_id and (start is None or datetime.fromisoformat(e["at"]) >= start)]
        models = Counter(str(e.get("model") or "unknown") for e in events)
        return {"period": period, "calls": len(events), "input_tokens": sum(int(e.get("input_tokens", 0)) for e in events),
                "output_tokens": sum(int(e.get("output_tokens", 0)) for e in events),
                "models": [{"model": model, "calls": calls} for model, calls in models.most_common()]}


llm_usage_service = LlmUsageService()
