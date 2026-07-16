"""Project-scoped workspace storage and prompt generation helpers."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..core.config import settings


class WorkspaceService:
    """Store project production material in one JSON document plus managed assets."""

    def __init__(self, data_dir: str | None = None):
        self.data_dir = Path(data_dir or settings.DATA_DIR)

    def _project_dir(self, project_id: str) -> Path:
        return self.data_dir / "projects" / project_id

    def _workspace_path(self, project_id: str) -> Path:
        return self._project_dir(project_id) / "workspace.json"

    def _default(self) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        return {
            "script": {"title": "", "content": "", "updated_at": now},
            "scenes": [],
            "knowledge": [],
            "assets": [],
            "generated_prompts": [],
            "agent_runs": [],
            "updated_at": now,
        }

    def load(self, project_id: str) -> dict:
        path = self._workspace_path(project_id)
        if not path.exists():
            return self._default()
        with path.open("r", encoding="utf-8") as file:
            workspace = json.load(file)
        default = self._default()
        for key, value in default.items():
            workspace.setdefault(key, value)
        return workspace

    def save(self, project_id: str, workspace: dict) -> dict:
        path = self._workspace_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        workspace["updated_at"] = datetime.now(timezone.utc).isoformat()
        temporary = path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(workspace, file, ensure_ascii=False, indent=2)
        temporary.replace(path)
        return workspace

    def filtered_for_capabilities(self, workspace: dict, capabilities: set[str]) -> dict:
        """Return only resources the current project member is allowed to read."""
        result = json.loads(json.dumps(workspace))
        if "script:read" not in capabilities:
            result["script"] = {"title": "", "content": "", "updated_at": ""}
            result["scenes"] = []
        if "knowledge:read" not in capabilities:
            result["knowledge"] = []
        if "assets:read" not in capabilities:
            result["assets"] = []
        if "prompts:read" not in capabilities:
            result["generated_prompts"] = []
        if "agent:run" not in capabilities:
            result["agent_runs"] = []
        return result

    def update_script(self, project_id: str, title: str, content: str) -> dict:
        workspace = self.load(project_id)
        workspace["script"] = {
            "title": title.strip(),
            "content": content.strip(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        return self.save(project_id, workspace)

    def analyze_script(self, project_id: str) -> dict:
        workspace = self.load(project_id)
        content = workspace["script"].get("content", "").strip()
        if not content:
            raise ValueError("Save a script before running a breakdown")

        blocks = [block.strip() for block in re.split(r"\n\s*\n", content) if block.strip()]
        if not blocks:
            blocks = [content]
        scenes = []
        for index, block in enumerate(blocks, start=1):
            first_line = block.splitlines()[0].strip()
            scenes.append({
                "scene_id": str(uuid.uuid4()),
                "episode": 1,
                "scene_number": index,
                "title": first_line[:80] or f"Scene {index}",
                "summary": block[:500],
                "shots": [{
                    "shot_id": str(uuid.uuid4()),
                    "order": 1,
                    "description": block[:500],
                    "camera": "medium shot",
                    "duration_seconds": 5,
                }],
            })
        workspace["scenes"] = scenes
        return self.save(project_id, workspace)

    def add_knowledge(self, project_id: str, title: str, content: str, tags: list[str]) -> dict:
        workspace = self.load(project_id)
        item = {
            "knowledge_id": str(uuid.uuid4()),
            "title": title.strip(),
            "content": content.strip(),
            "tags": [tag.strip() for tag in tags if tag.strip()],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        workspace["knowledge"].append(item)
        self.save(project_id, workspace)
        return item

    def add_asset(self, project_id: str, source_path: Path, filename: str, media_type: str) -> dict:
        workspace = self.load(project_id)
        asset_id = str(uuid.uuid4())
        extension = Path(filename).suffix.lower()
        target = self._project_dir(project_id) / "assets" / f"{asset_id}{extension}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target)
        item = {
            "asset_id": asset_id,
            "filename": filename,
            "media_type": media_type,
            "size_bytes": target.stat().st_size,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        workspace["assets"].append(item)
        self.save(project_id, workspace)
        return item

    def get_asset_path(self, project_id: str, asset_id: str) -> tuple[dict, Path] | None:
        workspace = self.load(project_id)
        asset = next((item for item in workspace["assets"] if item["asset_id"] == asset_id), None)
        if not asset:
            return None
        matches = list((self._project_dir(project_id) / "assets").glob(f"{asset_id}.*"))
        return (asset, matches[0]) if matches else None

    def generate_prompt(self, project_id: str, scene_id: str, shot_id: str | None = None) -> dict:
        workspace = self.load(project_id)
        scene = next((item for item in workspace["scenes"] if item["scene_id"] == scene_id), None)
        if not scene:
            raise ValueError("Scene not found")
        shot = next((item for item in scene["shots"] if item["shot_id"] == shot_id), None) if shot_id else scene["shots"][0]
        if not shot:
            raise ValueError("Shot not found")

        knowledge = "\n".join(
            f"- {item['title']}: {item['content']}" for item in workspace["knowledge"][:8]
        )
        asset_names = ", ".join(item["filename"] for item in workspace["assets"][:8])
        prompt = "\n".join(part for part in [
            f"Cinematic shot for {workspace['script'].get('title') or 'the project'}.",
            f"Scene: {scene['title']}. {scene['summary']}",
            f"Shot: {shot['description']}",
            f"Camera: {shot.get('camera', 'medium shot')}; target duration: {shot.get('duration_seconds', 5)} seconds.",
            f"Reference knowledge:\n{knowledge}" if knowledge else "",
            f"Available reference assets: {asset_names}." if asset_names else "",
            "Describe subject, action, environment, lighting, composition, camera movement, and cinematic mood with clear visual continuity.",
        ] if part)
        item = {
            "prompt_id": str(uuid.uuid4()),
            "scene_id": scene_id,
            "shot_id": shot["shot_id"],
            "episode": scene.get("episode", 1),
            "batch_index": shot.get("order", 1),
            "content": prompt,
            "generation_count": 1,
            "model_used": "project-template",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "annotation_id": None,
        }
        workspace["generated_prompts"].append(item)
        self.save(project_id, workspace)
        return item

    def attach_annotation(self, project_id: str, prompt_id: str, annotation_id: str) -> None:
        workspace = self.load(project_id)
        for prompt in workspace["generated_prompts"]:
            if prompt["prompt_id"] == prompt_id:
                prompt["annotation_id"] = annotation_id
                break
        self.save(project_id, workspace)


workspace_service = WorkspaceService()
