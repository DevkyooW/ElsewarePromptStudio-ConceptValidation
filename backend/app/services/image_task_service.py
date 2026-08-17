"""Persistent cross-module image-generation task history."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any

from ..core.config import settings
from ..core.file_operation_queue import atomic_replace, file_operation_queue, read_text_with_retry


def queued_image_tasks(operation):
    @wraps(operation)
    def wrapped(self, *args, **kwargs):
        with file_operation_queue.acquire(self.index):
            return operation(self, *args, **kwargs)
    return wrapped

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ImageTaskService:
    def __init__(self, data_dir: str | None = None, max_tasks_per_user: int | None = None) -> None:
        self.root = Path(data_dir or settings.DATA_DIR) / "image-tasks"
        self.index = self.root / "tasks.json"
        self.max_tasks_per_user = max_tasks_per_user or settings.IMAGE_TASK_RETENTION_PER_USER

    def _load(self) -> list[dict[str, Any]]:
        try:
            value = json.loads(read_text_with_retry(self.index))
            return value if isinstance(value, list) else []
        except FileNotFoundError:
            return []
        except ValueError:
            return []

    def _save(self, tasks: list[dict[str, Any]]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(dir=self.root, prefix="tasks-", suffix=".tmp")
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(tasks, file, ensure_ascii=False, indent=2)
            atomic_replace(temporary, self.index)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    @queued_image_tasks
    def create(self, user_id: str, *, source: str, prompt: str, reference_paths: list[Path] | None = None, settings_data: dict[str, Any] | None = None, prune: bool = True) -> dict[str, Any]:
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
        if prune:
            self._prune(user_id)
        return task

    @queued_image_tasks
    def create_group(self, user_id: str, child_ids: list[str], *, prompt: str) -> dict[str, Any]:
        tasks = self._load()
        children = [task for task in tasks if task.get("task_id") in child_ids and task.get("user_id") == user_id and task.get("task_type") != "group"]
        if len(children) != len(set(child_ids)) or len(children) < 2 or len(children) > 3:
            raise ValueError("A multi-model task requires 2 to 3 valid child tasks")
        group_id = str(uuid.uuid4())
        now = _now()
        group = {"task_id": group_id, "user_id": user_id, "source": "imagegen-hub", "task_type": "group", "child_ids": [child["task_id"] for child in children], "status": "queued", "progress": 0, "prompt": prompt, "references": [], "settings": {"models": [child.get("settings", {}) for child in children]}, "outputs": [], "error": None, "created_at": now, "updated_at": now}
        for child in children:
            child["parent_id"] = group_id
        tasks.append(group)
        self._save(tasks)
        self._sync_group(group_id)
        self._prune(user_id)
        return self.get_by_id(group_id) or group

    @queued_image_tasks
    def update(self, task_id: str, **changes: Any) -> dict[str, Any] | None:
        tasks = self._load()
        for task in tasks:
            if task.get("task_id") == task_id:
                task.update(changes)
                task["updated_at"] = _now()
                self._save(tasks)
                parent_id = str(task.get("parent_id") or "")
                if parent_id:
                    self._sync_group(parent_id)
                if task.get("status") in {"completed", "failed"}:
                    self._prune(str(task.get("user_id", "")))
                return task
        return None

    def _sync_group(self, group_id: str) -> None:
        tasks = self._load()
        group = next((task for task in tasks if task.get("task_id") == group_id and task.get("task_type") == "group"), None)
        if not group:
            return
        child_ids = set(group.get("child_ids", []))
        children = [task for task in tasks if task.get("task_id") in child_ids]
        if not children:
            return
        statuses = [child.get("status", "queued") for child in children]
        if all(status == "completed" for status in statuses):
            status = "completed"
        elif all(status in {"completed", "failed"} for status in statuses):
            status = "failed" if all(item == "failed" for item in statuses) else "completed"
        elif any(status == "running" for status in statuses):
            status = "running"
        else:
            status = "queued"
        group.update(status=status, progress=round(sum(int(child.get("progress", 0)) for child in children) / len(children)), error=None if status != "failed" else "All child tasks failed", updated_at=_now())
        self._save(tasks)

    @queued_image_tasks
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

    @queued_image_tasks
    def list_for_user(self, user_id: str, is_admin: bool = False) -> list[dict[str, Any]]:
        tasks = self._load()
        visible = tasks if is_admin else [task for task in tasks if task.get("user_id") == user_id]
        return sorted(visible, key=lambda task: task.get("created_at", ""), reverse=True)

    @queued_image_tasks
    def get(self, task_id: str, user_id: str, is_admin: bool = False) -> dict[str, Any] | None:
        return next((task for task in self._load() if task.get("task_id") == task_id and (is_admin or task.get("user_id") == user_id)), None)

    @queued_image_tasks
    def get_by_id(self, task_id: str) -> dict[str, Any] | None:
        return next((task for task in self._load() if task.get("task_id") == task_id), None)

    @queued_image_tasks
    def pending(self) -> list[dict[str, Any]]:
        return [task for task in self._load() if task.get("source") == "imagegen-hub" and task.get("status") in {"queued", "running"}]

    @queued_image_tasks
    def file(self, task_id: str, kind: str, index: int, user_id: str, is_admin: bool = False) -> Path | None:
        task = self.get(task_id, user_id, is_admin)
        items = task.get("references" if kind == "reference" else "outputs", []) if task else []
        if index < 0 or index >= len(items):
            return None
        path = Path(items[index].get("path", ""))
        return path if path.exists() else None

    def _prune(self, user_id: str) -> None:
        tasks = self._load()
        # A multi-model tree is one retained history item; its children expire with it.
        owned = sorted((task for task in tasks if task.get("user_id") == user_id and not task.get("parent_id")), key=lambda task: task.get("created_at", ""), reverse=True)
        expired = owned[self.max_tasks_per_user:]
        if not expired:
            return
        expired_ids = {task["task_id"] for task in expired}
        for task in expired:
            expired_ids.update(task.get("child_ids", []))
        self._save([task for task in tasks if task.get("task_id") not in expired_ids])
        for task_id in expired_ids:
            shutil.rmtree(self.root / task_id, ignore_errors=True)


image_task_service = ImageTaskService()
