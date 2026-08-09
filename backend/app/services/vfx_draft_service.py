"""VFX image-generation drafts.

Users do not have to wait at the UI for images: drafts are stored server-side,
generation runs asynchronously, returned images are attached to their draft
automatically, and each draft has an auto-generate switch. Confirming an
image imports it into the project VFX reference library; naming and final
acceptance always stay with the user.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..core.config import settings
from .imagegen_service import ImageGenError, ImageGenService, imagegen_service, media_type_from_bytes
from .imagegen_hub_service import ImageGenHubError, ImageGenHubService, imagegen_hub_service
from .image_task_service import image_task_service
from .image_quota_service import image_quota_service
from .workspace_service import WorkspaceService, workspace_service

logger = logging.getLogger(__name__)

_MAX_DRAFTS_PER_PROJECT = 50
_MAX_IMAGES_PER_DRAFT = 24
_MEDIA_EXTENSIONS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VfxDraftError(Exception):
    pass


class VfxDraftService:
    def __init__(
        self,
        data_dir: str | None = None,
        workspace: WorkspaceService | None = None,
        imagegen: ImageGenService | None = None,
        imagegen_hub: ImageGenHubService | None = None,
    ) -> None:
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self.workspace = workspace or workspace_service
        self.imagegen = imagegen or imagegen_service
        self.imagegen_hub = imagegen_hub or imagegen_hub_service
        self._lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task] = {}

    # -------------------- storage helpers --------------------

    def _drafts_dir(self, project_id: str) -> Path:
        return self.data_dir / "projects" / project_id / "vfx-drafts"

    def _index_path(self, project_id: str) -> Path:
        return self._drafts_dir(project_id) / "drafts.json"

    def _images_dir(self, project_id: str, draft_id: str) -> Path:
        return self._drafts_dir(project_id) / "images" / draft_id

    def _load(self, project_id: str) -> list[dict[str, Any]]:
        path = self._index_path(project_id)
        if not path.exists():
            return []
        try:
            drafts = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("VFX draft index unreadable for project %s", project_id)
            return []
        return drafts if isinstance(drafts, list) else []

    def _save(self, project_id: str, drafts: list[dict[str, Any]]) -> None:
        directory = self._drafts_dir(project_id)
        directory.mkdir(parents=True, exist_ok=True)
        path = self._index_path(project_id)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(drafts, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _find(self, drafts: list[dict[str, Any]], draft_id: str) -> dict[str, Any] | None:
        for draft in drafts:
            if draft.get("draft_id") == draft_id:
                return draft
        return None

    # -------------------- public API --------------------

    def list_drafts(self, project_id: str) -> list[dict[str, Any]]:
        return sorted(self._load(project_id), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_draft(self, project_id: str, draft_id: str) -> dict[str, Any] | None:
        return self._find(self._load(project_id), draft_id)

    def create_draft(
        self,
        project_id: str,
        user_id: str,
        *,
        prompt: str,
        title: str = "",
        negative_prompt: str = "",
        reference_ids: list[str] | None = None,
        images_per_request: int = 1,
        auto_generate: bool = True,
        provider_id: str = "",
        model_id: str = "",
        size: str = "1024x1024",
        enable_web_search: bool = False,
        sequential_image_generation: bool = False,
    ) -> dict[str, Any]:
        prompt = prompt.strip()
        if not prompt:
            raise VfxDraftError("Prompt is required")
        if len(prompt) > 16000:
            raise VfxDraftError("Prompt is too long")
        drafts = self._load(project_id)
        if len(drafts) >= _MAX_DRAFTS_PER_PROJECT:
            raise VfxDraftError("Too many drafts in this project")
        valid_reference_ids = self._filter_reference_ids(project_id, reference_ids)
        draft = {
            "draft_id": str(uuid.uuid4()),
            "title": title.strip()[:180],
            "prompt": prompt,
            "negative_prompt": str(negative_prompt or "").strip()[:4000],
            "reference_ids": valid_reference_ids,
            "images_per_request": max(1, min(int(images_per_request or 1), 4)),
            "auto_generate": bool(auto_generate),
            "provider_id": provider_id,
            "model_id": model_id,
            "size": size,
            "enable_web_search": bool(enable_web_search),
            "sequential_image_generation": bool(sequential_image_generation),
            "status": "draft",
            "error": None,
            "images": [],
            "created_by": user_id,
            "created_at": _now(),
            "updated_at": _now(),
        }
        drafts.append(draft)
        self._save(project_id, drafts)
        return draft

    def update_draft(
        self,
        project_id: str,
        draft_id: str,
        *,
        title: str | None = None,
        prompt: str | None = None,
        negative_prompt: str | None = None,
        reference_ids: list[str] | None = None,
        images_per_request: int | None = None,
        auto_generate: bool | None = None,
        provider_id: str | None = None,
        model_id: str | None = None,
        size: str | None = None,
        enable_web_search: bool | None = None,
        sequential_image_generation: bool | None = None,
    ) -> dict[str, Any] | None:
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            return None
        if draft.get("status") == "generating":
            raise VfxDraftError("Draft is currently generating")
        if title is not None:
            draft["title"] = title.strip()[:180]
        if prompt is not None:
            prompt = prompt.strip()
            if not prompt:
                raise VfxDraftError("Prompt is required")
            draft["prompt"] = prompt[:16000]
        if negative_prompt is not None:
            draft["negative_prompt"] = negative_prompt.strip()[:4000]
        if reference_ids is not None:
            draft["reference_ids"] = self._filter_reference_ids(project_id, reference_ids)
        if images_per_request is not None:
            draft["images_per_request"] = max(1, min(int(images_per_request or 1), 4))
        if auto_generate is not None:
            draft["auto_generate"] = bool(auto_generate)
        for key, value in {"provider_id": provider_id, "model_id": model_id, "size": size}.items():
            if value is not None:
                draft[key] = value
        if enable_web_search is not None:
            draft["enable_web_search"] = bool(enable_web_search)
        if sequential_image_generation is not None:
            draft["sequential_image_generation"] = bool(sequential_image_generation)
        draft["updated_at"] = _now()
        self._save(project_id, drafts)
        return draft

    def delete_draft(self, project_id: str, draft_id: str) -> bool:
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            return False
        task = self._tasks.pop(self._task_key(project_id, draft_id), None)
        if task and not task.done():
            task.cancel()
        drafts = [item for item in drafts if item.get("draft_id") != draft_id]
        self._save(project_id, drafts)
        shutil.rmtree(self._images_dir(project_id, draft_id), ignore_errors=True)
        return True

    def discard_image(self, project_id: str, draft_id: str, image_id: str) -> dict[str, Any] | None:
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            return None
        images = [item for item in draft.get("images", []) if item.get("image_id") != image_id]
        if len(images) == len(draft.get("images", [])):
            return None
        draft["images"] = images
        self._save(project_id, drafts)
        for path in self._images_dir(project_id, draft_id).glob(f"{image_id}.*"):
            path.unlink(missing_ok=True)
        return draft

    def confirm_image(
        self,
        project_id: str,
        draft_id: str,
        image_id: str,
        *,
        name: str,
        description: str = "",
        fx_family: str = "",
        category: str = "custom",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            raise VfxDraftError("Draft not found")
        image = next((item for item in draft.get("images", []) if item.get("image_id") == image_id), None)
        if not image:
            raise VfxDraftError("Image not found")
        if image.get("confirmed"):
            raise VfxDraftError("Image was already confirmed")
        source = self.image_path(project_id, draft_id, image_id)
        if not source or not source.exists():
            raise VfxDraftError("Image file is missing")
        reference = self.workspace.add_vfx_reference(
            project_id,
            source,
            source.name,
            image.get("media_type") or "image/png",
            name,
            description,
            fx_family=fx_family,
            category=category,
            source="imagegen-draft",
        )
        image["confirmed"] = True
        image["reference_id"] = reference["reference_id"]
        draft["updated_at"] = _now()
        self._save(project_id, drafts)
        return draft, reference

    def image_path(self, project_id: str, draft_id: str, image_id: str) -> Path | None:
        directory = self._images_dir(project_id, draft_id)
        if not directory.exists():
            return None
        for path in directory.glob(f"{image_id}.*"):
            return path
        return None

    # -------------------- async generation --------------------

    def _task_key(self, project_id: str, draft_id: str) -> str:
        return f"{project_id}:{draft_id}"

    def schedule_generation(
        self,
        project_id: str,
        draft_id: str,
        preferences: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Start generation in the background and return the current draft."""
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            raise VfxDraftError("Draft not found")
        key = self._task_key(project_id, draft_id)
        existing = self._tasks.get(key)
        if existing and not existing.done():
            return draft
        task = asyncio.get_running_loop().create_task(
            self._generate(project_id, draft_id, preferences or {})
        )
        self._tasks[key] = task
        draft["status"] = "generating"
        draft["error"] = None
        draft["updated_at"] = _now()
        self._save(project_id, drafts)
        return draft

    async def _generate(self, project_id: str, draft_id: str, preferences: dict[str, Any]) -> None:
        task_id: str | None = None
        try:
            drafts = self._load(project_id)
            draft = self._find(drafts, draft_id)
            if not draft:
                return
            reference_paths: list[Path] = []
            for reference_id in draft.get("reference_ids", []):
                found = self.workspace.get_vfx_reference_path(project_id, reference_id)
                if found:
                    _, path = found
                    reference_paths.append(path)
            image_quota_service.reserve(draft.get("created_by", ""), int(draft.get("images_per_request", 1) or 1))
            task = image_task_service.create(
                draft.get("created_by", ""), source="vfx-draft", prompt=draft.get("prompt", ""), reference_paths=reference_paths,
                settings_data={"project_id": project_id, "draft_id": draft_id, "provider_id": draft.get("provider_id", ""), "model_id": draft.get("model_id", ""), "negative_prompt": draft.get("negative_prompt", ""), "size": draft.get("size", "1024x1024"), "n": draft.get("images_per_request", 1), "enable_web_search": draft.get("enable_web_search", False), "sequential_image_generation": draft.get("sequential_image_generation", False)},
            )
            task_id = task["task_id"]
            image_task_service.update(task_id, status="running", progress=15)
            if draft.get("provider_id") and draft.get("model_id"):
                results = await self.imagegen_hub.generate(
                    draft["provider_id"], draft["model_id"], draft.get("prompt", ""),
                    negative_prompt=draft.get("negative_prompt", ""), reference_images=reference_paths,
                    size=draft.get("size", "1024x1024"), n=int(draft.get("images_per_request", 1) or 1),
                    enable_web_search=bool(draft.get("enable_web_search", False)),
                    sequential_image_generation=bool(draft.get("sequential_image_generation", False)),
                )
            else:
                # Compatibility for drafts created before the Hub integration.
                connection = self.imagegen.resolve_connection(preferences)
                results = await self.imagegen.generate(connection, draft.get("prompt", ""), count=int(draft.get("images_per_request", 1) or 1), reference_paths=reference_paths)
            async with self._lock:
                drafts = self._load(project_id)
                draft = self._find(drafts, draft_id)
                if not draft:
                    return
                directory = self._images_dir(project_id, draft_id)
                directory.mkdir(parents=True, exist_ok=True)
                if len(draft.get("images", [])) + len(results) > _MAX_IMAGES_PER_DRAFT:
                    results = results[: max(0, _MAX_IMAGES_PER_DRAFT - len(draft.get("images", [])))]
                task_outputs = []
                for result in results:
                    image_id = str(uuid.uuid4())
                    extension = _MEDIA_EXTENSIONS.get(result.media_type, ".png")
                    target = directory / f"{image_id}{extension}"
                    target.write_bytes(result.data)
                    task_outputs.append({"name": target.name, "path": str(target), "media_type": result.media_type, "size_bytes": len(result.data)})
                    draft.setdefault("images", []).append(
                        {
                            "image_id": image_id,
                            "media_type": media_type_from_bytes(result.data),
                            "size_bytes": len(result.data),
                            "confirmed": False,
                            "reference_id": None,
                            "revised_prompt": result.revised_prompt,
                            "created_at": _now(),
                        }
                    )
                draft["status"] = "completed"
                draft["error"] = None
                draft["updated_at"] = _now()
                self._save(project_id, drafts)
                image_task_service.complete(task_id, task_outputs)
        except (ImageGenError, ImageGenHubError, VfxDraftError) as error:
            if task_id:
                image_task_service.update(task_id, status="failed", progress=100, error=str(error))
            self._mark_failed(project_id, draft_id, str(error))
        except asyncio.CancelledError:
            self._mark_failed(project_id, draft_id, "Generation cancelled")
            raise
        except Exception as error:  # noqa: BLE001 - keep drafts alive on unexpected errors
            if task_id:
                image_task_service.update(task_id, status="failed", progress=100, error=str(error))
            logger.exception("VFX draft generation failed")
            self._mark_failed(project_id, draft_id, f"Unexpected error: {error}")
        finally:
            self._tasks.pop(self._task_key(project_id, draft_id), None)

    def _mark_failed(self, project_id: str, draft_id: str, message: str) -> None:
        drafts = self._load(project_id)
        draft = self._find(drafts, draft_id)
        if not draft:
            return
        draft["status"] = "failed"
        draft["error"] = message[:2000]
        draft["updated_at"] = _now()
        self._save(project_id, drafts)

    def recover_interrupted(self) -> int:
        """Reset drafts stuck in generating after a restart."""
        recovered = 0
        projects_dir = self.data_dir / "projects"
        if not projects_dir.exists():
            return 0
        for project_dir in projects_dir.iterdir():
            if not project_dir.is_dir():
                continue
            project_id = project_dir.name
            drafts = self._load(project_id)
            changed = False
            for draft in drafts:
                if draft.get("status") == "generating":
                    draft["status"] = "failed"
                    draft["error"] = "Generation was interrupted by a restart"
                    draft["updated_at"] = _now()
                    changed = True
                    recovered += 1
            if changed:
                self._save(project_id, drafts)
        return recovered

    # -------------------- helpers --------------------

    def _filter_reference_ids(self, project_id: str, reference_ids: list[str] | None) -> list[str]:
        if not reference_ids:
            return []
        known = {
            item.get("reference_id")
            for item in self.workspace.list_vfx_references(project_id)
        }
        unique: list[str] = []
        for reference_id in reference_ids[:4]:
            if reference_id in known and reference_id not in unique:
                unique.append(reference_id)
        return unique


vfx_draft_service = VfxDraftService()
