"""Durable, project-scoped Agent run storage.

Runs live outside ``workspace.json`` so streamed output cannot overwrite script,
knowledge, or asset edits made while an Agent is working.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from ..core.config import settings


class AgentRunStore:
    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self._lock = threading.RLock()

    def _runs_dir(self, project_id: str) -> Path:
        return self.data_dir / "projects" / project_id / "agent-runs"

    def _path(self, project_id: str, run_id: str) -> Path:
        safe_id = "".join(character for character in run_id if character.isalnum() or character in {"-", "_"})
        if not safe_id or safe_id != run_id:
            raise ValueError("Invalid Agent run ID")
        return self._runs_dir(project_id) / f"{safe_id}.json"

    def save(self, project_id: str, run: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            path = self._path(project_id, str(run["run_id"]))
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(path)
            return run

    def get(self, project_id: str, run_id: str) -> dict[str, Any] | None:
        path = self._path(project_id, run_id)
        if not path.exists():
            return None
        with self._lock:
            return json.loads(path.read_text(encoding="utf-8"))

    def list(self, project_id: str) -> list[dict[str, Any]]:
        directory = self._runs_dir(project_id)
        if not directory.exists():
            return []
        runs: list[dict[str, Any]] = []
        with self._lock:
            for path in directory.glob("*.json"):
                try:
                    runs.append(json.loads(path.read_text(encoding="utf-8")))
                except (OSError, json.JSONDecodeError):
                    continue
        runs.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return runs

    def update(self, project_id: str, run_id: str, update: Callable[[dict[str, Any]], None]) -> dict[str, Any] | None:
        with self._lock:
            run = self.get(project_id, run_id)
            if not run:
                return None
            update(run)
            return self.save(project_id, run)

    def delete(self, project_id: str, run_id: str) -> bool:
        with self._lock:
            path = self._path(project_id, run_id)
            if not path.exists():
                return False
            path.unlink()
            return True

    def purge_expired(self, retention_months: int) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=30 * max(1, min(retention_months, 6)))
        removed = 0
        for project_id in self.project_ids():
            for run in self.list(project_id):
                if run.get("status") == "running":
                    continue
                try:
                    created_at = datetime.fromisoformat(str(run.get("created_at", "")).replace("Z", "+00:00"))
                except ValueError:
                    continue
                if created_at < cutoff and self.delete(project_id, str(run.get("run_id", ""))):
                    removed += 1
        return removed

    def project_ids(self) -> list[str]:
        root = self.data_dir / "projects"
        if not root.exists():
            return []
        return [path.name for path in root.iterdir() if path.is_dir() and path.name != "_index"]


agent_run_store = AgentRunStore()
