"""Persistent cross-module image-generation task history."""
from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..core.config import settings

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ImageTaskService:
    def __init__(self, data_dir: str | None = None, max_tasks_per_user: int | None = None) -> None:
        self.root = Path(data_dir or settings.DATA_DIR) / "image-tasks"
        self.index = self.root / "tasks.json"
        self.max_tasks_per_user = max_tasks_per_user or settings.IMAGE_TASK_RETENTION_PER_USER

    def _load(self) -> list[dict[str, Any]]:
        try:
            value = json.loads(self.index.read_text(encoding="utf-8"))
            return value if isinstance(value, list) else []
        except (OSError, ValueError):
            return []

    def _save(self, tasks: list[dict[str, Any]]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = self.index.with_suffix(".tmp")
        temporary.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.index)

    def create(self, user_id: str, *, source: str, prompt: str, reference_paths: list[Path] | None = None, settings_data: dict[str, Any] | None = None) -> dict[str, Any]:
        tasks = self._load()
        task_id = str(uuid.uuid4())
        references = []
        directory = self.root / task_id / "references"
        for index, path in enumerate(reference_paths or []):
            if not path.exists():
                continue
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"{index + 1}{path.suffix.lower()}"
            shutil.copy2(path, target)
            references.append({"name": path.name, "path": str(target)})
        task = {"task_id": task_id, "user_id": user_id, "source": source, "status": "queued", "progress": 0, "prompt": prompt, "references": references, "settings": settings_data or {}, "outputs": [], "error": None, "created_at": _now(), "updated_at": _now()}
        tasks.append(task)
        self._save(tasks)
        self._prune(user_id)
        return task

    def update(self, task_id: str, **changes: Any) -> dict[str, Any] | None:
        tasks = self._load()
        for task in tasks:
            if task.get("task_id") == task_id:
                task.update(changes)
                task["updated_at"] = _now()
                self._save(tasks)
                if task.get("status") in {"completed", "failed"}:
                    self._prune(str(task.get("user_id", "")))
                return task
        return None

    def complete(self, task_id: str, outputs: list[dict[str, Any]]) -> dict[str, Any] | None:
        stored = []
        directory = self.root / task_id / "outputs"
        for index, output in enumerate(outputs):
            source = Path(output.get("path", ""))
            if not source.exists():
                continue
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"{index + 1}{source.suffix.lower()}"
            shutil.copy2(source, target)
            stored.append({**output, "name": output.get("name") or source.name, "path": str(target)})
        return self.update(task_id, status="completed", progress=100, outputs=stored)

    def list_for_user(self, user_id: str, is_admin: bool = False) -> list[dict[str, Any]]:
        tasks = self._load()
        visible = tasks if is_admin else [task for task in tasks if task.get("user_id") == user_id]
        return sorted(visible, key=lambda task: task.get("created_at", ""), reverse=True)

    def get(self, task_id: str, user_id: str, is_admin: bool = False) -> dict[str, Any] | None:
        return next((task for task in self._load() if task.get("task_id") == task_id and (is_admin or task.get("user_id") == user_id)), None)

    def get_by_id(self, task_id: str) -> dict[str, Any] | None:
        return next((task for task in self._load() if task.get("task_id") == task_id), None)

    def pending(self) -> list[dict[str, Any]]:
        return [task for task in self._load() if task.get("source") == "imagegen-hub" and task.get("status") in {"queued", "running"}]

    def file(self, task_id: str, kind: str, index: int, user_id: str, is_admin: bool = False) -> Path | None:
        task = self.get(task_id, user_id, is_admin)
        items = task.get("references" if kind == "reference" else "outputs", []) if task else []
        if index < 0 or index >= len(items):
            return None
        path = Path(items[index].get("path", ""))
        return path if path.exists() else None

    def _prune(self, user_id: str) -> None:
        tasks = self._load()
        owned = sorted((task for task in tasks if task.get("user_id") == user_id), key=lambda task: task.get("created_at", ""), reverse=True)
        expired = owned[self.max_tasks_per_user:]
        if not expired:
            return
        expired_ids = {task["task_id"] for task in expired}
        self._save([task for task in tasks if task.get("task_id") not in expired_ids])
        for task_id in expired_ids:
            shutil.rmtree(self.root / task_id, ignore_errors=True)


image_task_service = ImageTaskService()
