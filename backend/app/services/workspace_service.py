"""Project-scoped workspace storage and prompt generation helpers."""

from __future__ import annotations

import json
import math
import hashlib
import re
import mimetypes
import shutil
import uuid
import zipfile
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from ..core.config import settings
from ..core.project_presets import project_working_language
from .project_service import project_service


class BreakdownConfirmationRequired(ValueError):
    def __init__(self, diagnostics: dict):
        super().__init__("Large script-breakdown repairs require confirmation")
        self.diagnostics = diagnostics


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
            "script_revisions": [],
            "active_script_revision_id": None,
            "script_draft": None,
            "source_registry": {
                "registry_version": "1.0",
                "strict_anchors": [],
                "scene_mentions": [],
                "special_term_mentions": [],
                "entity_mapping_proposals": [],
            },
            "scenes": [],
            "analysis_history": [],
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
        for item in workspace["knowledge"]:
            item.setdefault("kind", "general")
            item.setdefault("asset_ids", [])
        for asset in workspace["assets"]:
            asset.setdefault("associations", [])
        workspace["source_registry"].setdefault("entity_mapping_proposals", [])
        if self._ensure_source_revision(workspace):
            self.save(project_id, workspace)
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
        if "script:read" in capabilities:
            result["script_revisions"] = [
                {key: value for key, value in revision.items() if key != "content"}
                for revision in result.get("script_revisions", [])
            ]
        if "script:read" not in capabilities:
            result["script"] = {"title": "", "content": "", "updated_at": ""}
            result["script_revisions"] = []
            result["active_script_revision_id"] = None
            result["script_draft"] = None
            result["source_registry"] = {
                "registry_version": "1.0", "strict_anchors": [],
                "scene_mentions": [], "special_term_mentions": [], "entity_mapping_proposals": [],
            }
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
        if workspace.get("script_revisions") and not workspace.get("script_draft"):
            raise ValueError("Create a new script version before editing the locked script")
        self._activate_script_revision(
            workspace,
            title=title.strip(),
            content=self._to_markdown(content),
            source_type="editor",
            script_format="markdown",
        )
        return self.save(project_id, workspace)

    def create_script_draft(self, project_id: str) -> dict:
        workspace = self.load(project_id)
        if not workspace.get("active_script_revision_id"):
            raise ValueError("Upload or save the first script version before creating a new version")
        if workspace.get("script_draft"):
            return self.save(project_id, workspace)
        active = next(item for item in workspace["script_revisions"] if item["revision_id"] == workspace["active_script_revision_id"])
        workspace["script_draft"] = {
            "draft_id": f"draft_{uuid.uuid4().hex}", "base_revision_id": active["revision_id"],
            "revision_number": len(workspace["script_revisions"]) + 1, "title": active.get("title", ""),
            "content": active.get("content", ""), "created_at": datetime.now(timezone.utc).isoformat(),
        }
        return self.save(project_id, workspace)

    def apply_agent_script_draft(self, project_id: str, result: dict, *, auto_activate: bool = False) -> dict:
        content = str(result.get("revised_script") or "").strip()
        if not content:
            raise ValueError("Agent returned no revised script")
        workspace = self.load(project_id)
        if not workspace.get("script_draft"):
            self.create_script_draft(project_id)
            workspace = self.load(project_id)
        workspace["script_draft"]["content"] = self._to_markdown(content)
        workspace["script_draft"]["title"] = str(result.get("revised_title") or workspace["script_draft"].get("title") or "")[:180]
        workspace["script_draft"]["updated_by_agent"] = True
        workspace["script_draft"]["change_summary"] = str(result.get("change_summary") or "")
        self.save(project_id, workspace)
        if auto_activate:
            return self.update_script(project_id, workspace["script_draft"]["title"], workspace["script_draft"]["content"])
        return workspace

    def compare_script_revisions(self, project_id: str, left_id: str, right_id: str) -> dict:
        workspace = self.load(project_id)
        versions = {item["revision_id"]: item for item in workspace.get("script_revisions", [])}
        if workspace.get("script_draft"):
            versions[workspace["script_draft"]["draft_id"]] = workspace["script_draft"]
        if left_id not in versions or right_id not in versions:
            raise ValueError("Script version not found")
        left, right = versions[left_id], versions[right_id]
        left_text = str(left.get("content", ""))
        right_text = str(right.get("content", ""))
        changes = self._fast_script_diff(left_text, right_text)
        return {"left": left, "right": right, "changes": changes, "algorithm": "line-linear-refine-v1"}

    @staticmethod
    def _fast_script_diff(left_text: str, right_text: str) -> list[dict]:
        """Diff scripts by lines, then tighten changed blocks in linear time.

        Character-level SequenceMatcher has pathological memory/time behavior
        on long, repetitive scripts. Line matching dramatically reduces the
        sequence size; common-prefix/suffix refinement keeps highlights useful
        without another quadratic pass.
        """
        if left_text == right_text:
            return []
        left_lines = left_text.splitlines(keepends=True)
        right_lines = right_text.splitlines(keepends=True)
        left_offsets = [0]
        right_offsets = [0]
        for line in left_lines:
            left_offsets.append(left_offsets[-1] + len(line))
        for line in right_lines:
            right_offsets.append(right_offsets[-1] + len(line))

        matcher = SequenceMatcher(None, left_lines, right_lines, autojunk=True)
        changes: list[dict] = []
        for tag, left_start_line, left_end_line, right_start_line, right_end_line in matcher.get_opcodes():
            if tag == "equal":
                continue
            left_start, left_end = left_offsets[left_start_line], left_offsets[left_end_line]
            right_start, right_end = right_offsets[right_start_line], right_offsets[right_end_line]
            if tag == "replace":
                left_block = left_text[left_start:left_end]
                right_block = right_text[right_start:right_end]
                prefix = 0
                shared = min(len(left_block), len(right_block))
                while prefix < shared and left_block[prefix] == right_block[prefix]:
                    prefix += 1
                suffix = 0
                while suffix < shared - prefix and left_block[-1 - suffix] == right_block[-1 - suffix]:
                    suffix += 1
                left_start += prefix
                right_start += prefix
                left_end -= suffix
                right_end -= suffix
            changes.append({"tag": tag, "left_start": left_start, "left_end": left_end,
                            "right_start": right_start, "right_end": right_end})
        return changes

    def activate_script_revision(self, project_id: str, revision_id: str, *, rollback_downstream: bool = False) -> dict:
        workspace = self.load(project_id)
        revision = next((item for item in workspace.get("script_revisions", []) if item["revision_id"] == revision_id), None)
        if not revision:
            raise ValueError("Script version not found")
        previous_id = workspace.get("active_script_revision_id")
        workspace["active_script_revision_id"] = revision_id
        workspace["script"] = {**workspace.get("script", {}), "title": revision.get("title", ""), "content": revision["content"],
                               "revision_id": revision_id, "sha256": revision["sha256"], "updated_at": datetime.now(timezone.utc).isoformat()}
        workspace["script_draft"] = None
        if rollback_downstream:
            workspace["scenes"] = []
            workspace["analysis_history"] = []
            workspace["generated_prompts"] = []
        else:
            self._mark_scenes_for_revision(workspace, previous_id, revision_id, revision["content"])
        return self.save(project_id, workspace)

    def import_script(self, project_id: str, source_path: Path, filename: str) -> dict:
        """Convert a supported script source into Markdown and retain the original file."""
        extension = Path(filename).suffix.lower()
        if extension not in {".pdf", ".txt", ".doc", ".docx", ".md", ".markdown"}:
            raise ValueError("Unsupported script format. Use PDF, TXT, DOC, DOCX, or Markdown")
        content = self._extract_script_text(source_path, extension)
        if not content.strip():
            raise ValueError("No readable text was found in the script file")
        title = Path(filename).stem
        workspace = self.load(project_id)
        if workspace.get("script_revisions") and not workspace.get("script_draft"):
            raise ValueError("Create a new script version before importing a replacement file")
        source_dir = self._project_dir(project_id) / "scripts"
        source_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4()}{extension}"
        shutil.copyfile(source_path, source_dir / stored_name)
        if workspace.get("script_revisions"):
            draft = workspace.get("script_draft")
            draft.update({"title": title, "content": self._to_markdown(content), "source_type": "import",
                          "source_filename": filename, "source_path": stored_name})
            return self.save(project_id, workspace)
        self._activate_script_revision(
            workspace,
            title=title,
            content=self._to_markdown(content),
            source_type="import",
            script_format="markdown",
            source_filename=filename,
            source_path=stored_name,
        )
        return self.save(project_id, workspace)

    def _mark_scenes_for_revision(self, workspace: dict, previous_id: str | None, revision_id: str, content: str) -> None:
        for scene in workspace.get("scenes", []):
            source = str(scene.get("source_text") or "").strip()
            affected = bool(source and source not in content)
            scene["script_revision_id"] = scene.get("script_revision_id") or previous_id
            scene["target_script_revision_id"] = revision_id
            scene["script_change_affected"] = affected
            scene["revision_alignment_status"] = "needs_review" if affected else "current"

    @staticmethod
    def _script_digest(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def _ensure_source_revision(self, workspace: dict) -> bool:
        """Upgrade legacy workspaces in memory without changing their source text."""
        workspace.setdefault("script_revisions", [])
        workspace.setdefault("active_script_revision_id", None)
        workspace.setdefault("source_registry", {
            "registry_version": "1.0",
            "strict_anchors": [],
            "scene_mentions": [],
            "special_term_mentions": [],
            "entity_mapping_proposals": [],
        })
        script = workspace.get("script", {})
        content = script.get("content", "")
        if not content or workspace["active_script_revision_id"]:
            return False
        normalized = self._to_markdown(content)
        revision_id = f"script_{uuid.uuid4().hex}"
        revision = {
            "revision_id": revision_id,
            "revision_number": 1,
            "title": script.get("title", ""),
            "content": normalized,
            "sha256": self._script_digest(normalized),
            "format": script.get("format", "markdown"),
            "source_type": "legacy_migration",
            "source_filename": script.get("source_filename"),
            "source_path": script.get("source_path"),
            "created_at": script.get("updated_at") or datetime.now(timezone.utc).isoformat(),
            "immutable": True,
        }
        workspace["script_revisions"].append(revision)
        workspace["active_script_revision_id"] = revision_id
        workspace["script"] = {**script, "content": normalized, "revision_id": revision_id, "sha256": revision["sha256"]}
        scenes = workspace.get("scenes") or self._build_scenes(normalized)
        workspace["scenes"] = scenes
        workspace["source_registry"] = self._build_source_registry(revision_id, scenes, workspace.get("source_registry"))
        return True

    def _activate_script_revision(
        self,
        workspace: dict,
        *,
        title: str,
        content: str,
        source_type: str,
        script_format: str,
        source_filename: str | None = None,
        source_path: str | None = None,
    ) -> dict:
        self._ensure_source_revision(workspace)
        digest = self._script_digest(content)
        existing = None if workspace.get("script_draft") else next((item for item in workspace["script_revisions"] if item.get("sha256") == digest), None)
        now = datetime.now(timezone.utc).isoformat()
        if existing:
            revision = existing
        else:
            revision = {
                "revision_id": f"script_{uuid.uuid4().hex}",
                "revision_number": len(workspace["script_revisions"]) + 1,
                "title": title,
                "content": content,
                "sha256": digest,
                "format": script_format,
                "source_type": source_type,
                "source_filename": source_filename,
                "source_path": source_path,
                "created_at": now,
                "immutable": True,
            }
            workspace["script_revisions"].append(revision)
        workspace["active_script_revision_id"] = revision["revision_id"]
        previous_revision_id = workspace.get("script", {}).get("revision_id")
        workspace["script"] = {
            "title": title,
            "content": content,
            "format": script_format,
            "source_filename": source_filename,
            "source_path": source_path,
            "revision_id": revision["revision_id"],
            "sha256": digest,
            "updated_at": now,
        }
        workspace["script_draft"] = None
        # Saving/importing establishes the immutable source revision only. The user
        # explicitly chooses rule-based or semantic breakdown afterwards.
        source_scenes = self._build_scenes(content)
        if workspace.get("scenes"):
            self._mark_scenes_for_revision(workspace, previous_revision_id, revision["revision_id"], content)
        else:
            workspace["scenes"] = []
        workspace["source_registry"] = self._build_source_registry(
            revision["revision_id"], source_scenes, workspace.get("source_registry")
        )
        return revision

    @staticmethod
    def _dialogue_parts(line: str) -> tuple[str, str] | None:
        match = re.match(r"^\s*(?:[（(].+?[）)]\s*)?([^：:]{1,32})[：:]\s*(.+)$", line)
        if not match:
            return None
        return match.group(1).strip(), match.group(2)

    def _build_source_registry(self, revision_id: str, scenes: list[dict], previous: dict | None = None) -> dict:
        """Index exact anchors while keeping mergeable source variants independent."""
        strict: list[dict] = []
        scene_mentions: list[dict] = []
        seen_characters: set[str] = set()
        for scene in scenes:
            occurrence = {
                "revision_id": revision_id,
                "scene_id": scene.get("scene_id"),
                "episode": scene.get("episode", 1),
                "scene_number": scene.get("scene_number", 1),
            }
            heading = scene.get("title", "")
            if heading:
                scene_mentions.append({
                    "mention_id": f"scene_mention_{uuid.uuid4().hex}",
                    "exact_text": heading,
                    "entity_id": None,
                    "mapping_status": "unreviewed",
                    "occurrence": occurrence,
                })
            for line in scene.get("dialogue_lines", []):
                parts = self._dialogue_parts(line)
                if not parts:
                    continue
                character, dialogue = parts
                if character not in seen_characters:
                    strict.append({
                        "anchor_id": f"anchor_{uuid.uuid4().hex}",
                        "kind": "character_name",
                        "exact_text": character,
                        "occurrence": occurrence,
                    })
                    seen_characters.add(character)
                strict.append({
                    "anchor_id": f"anchor_{uuid.uuid4().hex}",
                    "kind": "dialogue",
                    "exact_text": dialogue,
                    "source_line": line,
                    "character_name": character,
                    "occurrence": occurrence,
                })
        previous_special_terms = list((previous or {}).get("special_term_mentions", []))
        previous_mapping_proposals = list((previous or {}).get("entity_mapping_proposals", []))
        return {
            "registry_version": "1.0",
            "active_revision_id": revision_id,
            "strict_anchors": strict,
            "scene_mentions": scene_mentions,
            # Special terms are proposed by Skills/Agents or users. They are not
            # guessed by brittle tokenization rules, and every source variant is retained.
            "special_term_mentions": previous_special_terms,
            "entity_mapping_proposals": previous_mapping_proposals,
        }

    def _extract_script_text(self, path: Path, extension: str) -> str:
        if extension in {".txt", ".md", ".markdown"}:
            for encoding in ("utf-8", "utf-8-sig", "gb18030"):
                try:
                    return path.read_text(encoding=encoding)
                except UnicodeDecodeError:
                    continue
            raise ValueError("Script text encoding is not supported")
        if extension == ".pdf":
            return "\n\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
        if extension == ".docx":
            document = Document(str(path))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        # antiword is installed in the runtime image for legacy .doc files.
        from subprocess import run
        result = run(["antiword", str(path)], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise ValueError("Unable to convert this DOC file")
        return result.stdout

    @staticmethod
    def _to_markdown(content: str) -> str:
        lines = [line.rstrip() for line in content.replace("\r\n", "\n").split("\n")]
        return "\n".join(lines).strip() + "\n"

    @staticmethod
    def _dialogue_lines(block: str) -> list[str]:
        lines = []
        for line in block.splitlines():
            match = re.match(r"^\s*(?:[（(].+?[）)]\s*)?([^：:]{1,32})[：:]\s*(.+)$", line)
            if match:
                lines.append(line)
        return lines

    @staticmethod
    def _is_continuation_heading(title: str) -> bool:
        """Conservative fallback; the Script Skill handles broader semantic cases."""
        return bool(re.search(
            r"(?:接\s*上(?:文|场)?|续\s*上(?:文|场)?|承\s*接\s*上(?:文|场)?|同\s*上|"
            r"continuous|continuing|same\s+(?:location|scene))",
            title,
            re.IGNORECASE,
        ))

    def _build_scenes(self, content: str) -> list[dict]:
        episode = 1
        scene_number = 0
        scenes: list[dict] = []
        current: list[str] = []

        def flush() -> None:
            nonlocal scene_number, current
            block = "\n".join(current).strip()
            if not block:
                return
            scene_number += 1
            first_line = next((line.strip("# ").strip() for line in block.splitlines() if line.strip()), "")
            dialogue = self._dialogue_lines(block)
            previous = scenes[-1] if scenes else None
            continuation = self._is_continuation_heading(first_line)
            resolved_title = (
                (previous.get("resolved_title") or previous.get("title", ""))
                if continuation and previous else first_line
            )
            scenes.append({
                "scene_id": str(uuid.uuid4()),
                "episode": episode,
                "scene_number": scene_number,
                "title": first_line or f"Scene {scene_number}",
                "source_title": first_line or f"Scene {scene_number}",
                "resolved_title": resolved_title or first_line or f"Scene {scene_number}",
                "location_resolution_status": (
                    "resolved_from_previous" if continuation and previous
                    else "unresolved_continuation" if continuation
                    else "explicit"
                ),
                "continuation_of_scene_id": previous.get("scene_id") if continuation and previous else None,
                "continuation_of_source_scene_number": previous.get("scene_number") if continuation and previous else None,
                "summary": "",
                "source_text": block,
                "dialogue_lines": dialogue,
                "shots": [],
                "display_label": f"EP{episode:02d} Sc{scene_number:02d}",
            })
            current = []

        episode_pattern = re.compile(r"^\s*(?:#\s*)?(?:第\s*\d+\s*集|EP(?:ISODE)?\s*\d+)(?:\s|$)", re.IGNORECASE)
        scene_pattern = re.compile(r"^\s*(?:#{1,6}\s*)?(?:(?:场景\s*\d*|第\s*\d+\s*场|SC(?:ENE)?\s*\d+|INT\.?|EXT\.?|内景|外景)|\d+(?:[-.、]\d*)?)", re.IGNORECASE)
        for line in content.replace("\r\n", "\n").split("\n"):
            if episode_pattern.match(line):
                flush()
                number = re.search(r"\d+", line)
                episode = int(number.group()) if number else episode + 1
                scene_number = 0
                continue
            if scene_pattern.match(line) and current:
                flush()
            current.append(line)
        flush()
        if not scenes and content.strip():
            current = [content]
            flush()
        return scenes

    @staticmethod
    def _scene_number_from_title(title: str) -> int | None:
        patterns = [r"(?:第\s*|场景\s*|SC(?:ENE)?\s*)(\d+)\s*场?", r"^\s*(\d+)[.、]\s*"]
        for pattern in patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                return int(match.group(1))
        return None

    def _normalize_breakdown(self, scenes: list[dict]) -> tuple[list[dict], dict]:
        normalized: list[dict] = []
        seen_blocks: set[str] = set()
        duplicate_blocks = 0
        repaired_numbers = 0
        for scene in scenes:
            block_key = re.sub(r"\s+", " ", str(scene.get("source_text", "")).strip()).casefold()
            if block_key and block_key in seen_blocks:
                duplicate_blocks += 1
                continue
            seen_blocks.add(block_key)
            episode = max(1, int(scene.get("episode") or 1))
            expected = 1 + sum(1 for item in normalized if int(item.get("episode", 1)) == episode)
            explicit = self._scene_number_from_title(str(scene.get("source_title") or scene.get("title") or ""))
            if explicit is not None and explicit != expected:
                repaired_numbers += 1
            scene["episode"] = episode
            scene["scene_number"] = expected
            scene["display_label"] = f"EP{episode:02d} Sc{expected:02d}"
            source_title = str(scene.get("source_title") or scene.get("title") or f"Scene {expected}")
            scene["title"] = f"{scene['display_label']} · {source_title}"
            normalized.append(scene)
        repair_count = duplicate_blocks + repaired_numbers
        threshold = max(3, math.ceil(max(1, len(normalized)) * 0.25))
        diagnostics = {
            "scene_count": len(normalized), "duplicate_blocks_removed": duplicate_blocks,
            "scene_numbers_repaired": repaired_numbers, "repair_count": repair_count,
            "requires_confirmation": repair_count >= threshold,
        }
        return normalized, diagnostics

    def preview_rule_breakdown(self, project_id: str) -> dict:
        workspace = self.load(project_id)
        content = workspace["script"].get("content", "").strip()
        if not content:
            raise ValueError("Save a script before running a breakdown")
        scenes, diagnostics = self._normalize_breakdown(self._build_scenes(content))
        return {"scenes": scenes, "diagnostics": diagnostics}

    def analyze_script(self, project_id: str, *, confirm_large_repairs: bool = False) -> dict:
        workspace = self.load(project_id)
        content = workspace["script"].get("content", "").strip()
        if not content:
            raise ValueError("Save a script before running a breakdown")

        preview = self.preview_rule_breakdown(project_id)
        if preview["diagnostics"]["requires_confirmation"] and not confirm_large_repairs:
            raise BreakdownConfirmationRequired(preview["diagnostics"])
        workspace["scenes"] = preview["scenes"]
        for scene in workspace["scenes"]:
            scene.update({"script_revision_id": workspace.get("active_script_revision_id"), "target_script_revision_id": workspace.get("active_script_revision_id"),
                          "script_change_affected": False, "revision_alignment_status": "current"})
        workspace["source_registry"] = self._build_source_registry(workspace.get("active_script_revision_id", ""), workspace["scenes"], workspace.get("source_registry"))
        return self.save(project_id, workspace)

    def preview_semantic_breakdown(self, project_id: str, result: dict) -> dict:
        candidate = []
        for index, item in enumerate(result.get("scenes", []), start=1):
            if not isinstance(item, dict):
                continue
            episode = max(1, int(item.get("episode") or 1))
            source_text = str(item.get("source_text") or "").strip()
            title = str(item.get("title") or f"Scene {index}").strip()
            candidate.append({
                "scene_id": str(uuid.uuid4()), "episode": episode, "scene_number": int(item.get("scene_number") or index),
                "title": title, "source_title": title, "resolved_title": str(item.get("resolved_scene_title") or title),
                "location_resolution_status": "explicit", "continuation_of_scene_id": None, "continuation_of_source_scene_number": None,
                "summary": str(item.get("summary") or ""), "narrative_goal": str(item.get("narrative_goal") or ""),
                "conflict": str(item.get("conflict") or ""), "emotional_shift": str(item.get("emotional_shift") or ""),
                "continuity_notes": str(item.get("continuity_notes") or ""), "characters": item.get("characters") or [],
                "props": item.get("props") or [], "special_terms": item.get("special_terms") or [], "source_text": source_text,
                "dialogue_lines": self._dialogue_lines(source_text), "shots": [],
            })
        scenes, diagnostics = self._normalize_breakdown(candidate)
        script_content = self.load(project_id)["script"].get("content", "")
        if not scenes:
            raise ValueError("The semantic breakdown returned no scenes")
        rule_count = len(self._normalize_breakdown(self._build_scenes(script_content))[0])
        diagnostics["rule_scene_count"] = rule_count
        diagnostics["scene_count_difference"] = abs(len(scenes) - rule_count)
        source_chars = sum(len(re.sub(r"\s+", "", str(scene.get("source_text", "")))) for scene in scenes)
        script_chars = max(1, len(re.sub(r"\s+", "", script_content)))
        diagnostics["source_coverage"] = round(min(1.0, source_chars / script_chars), 3)
        if diagnostics["source_coverage"] < 0.6:
            diagnostics["requires_confirmation"] = True
        if rule_count and diagnostics["scene_count_difference"] >= max(3, math.ceil(rule_count * 0.3)):
            diagnostics["requires_confirmation"] = True
        return {"scenes": scenes, "diagnostics": diagnostics}

    def apply_semantic_breakdown(self, project_id: str, result: dict, *, source_run_id: str, confirm_large_repairs: bool = False) -> dict:
        workspace = self.load(project_id)
        preview = self.preview_semantic_breakdown(project_id, result)
        if preview["diagnostics"]["requires_confirmation"] and not confirm_large_repairs:
            raise BreakdownConfirmationRequired(preview["diagnostics"])
        workspace["scenes"] = preview["scenes"]
        for scene in workspace["scenes"]:
            scene.update({"script_revision_id": workspace.get("active_script_revision_id"), "target_script_revision_id": workspace.get("active_script_revision_id"),
                          "script_change_affected": False, "revision_alignment_status": "current"})
        workspace["source_registry"] = self._build_source_registry(workspace.get("active_script_revision_id", ""), workspace["scenes"], workspace.get("source_registry"))
        workspace.setdefault("analysis_history", []).append({"analysis_id": f"analysis_{uuid.uuid4().hex}", "source_run_id": source_run_id, "script_revision_id": workspace.get("active_script_revision_id"), "applied_at": datetime.now(timezone.utc).isoformat(), "kind": "semantic_breakdown", "diagnostics": preview["diagnostics"]})
        return self.save(project_id, workspace)

    def clear_scene_analysis(self, project_id: str) -> dict:
        """Remove derived scene analysis while retaining authoritative source segmentation."""
        workspace = self.load(project_id)
        for scene in workspace.get("scenes", []):
            for field in ("summary", "narrative_goal", "conflict", "emotional_shift", "continuity_notes"):
                scene[field] = ""
            for field in ("characters", "props", "special_terms", "shots"):
                scene[field] = []
        workspace["analysis_history"] = []
        workspace.setdefault("source_registry", {})["entity_mapping_proposals"] = []
        return self.save(project_id, workspace)

    def clear_scene_summaries(self, project_id: str) -> dict:
        """Clear only scene content summaries, preserving segmentation and other analysis."""
        workspace = self.load(project_id)
        for scene in workspace.get("scenes", []):
            scene["summary"] = ""
            scene["analysis_updated_at"] = datetime.now(timezone.utc).isoformat()
        return self.save(project_id, workspace)

    def delete_all_scenes(self, project_id: str) -> dict:
        """Delete scene records and scene-scoped derived data without changing the script revision."""
        workspace = self.load(project_id)
        scene_ids = {scene.get("scene_id") for scene in workspace.get("scenes", [])}
        workspace["scenes"] = []
        workspace["analysis_history"] = []
        workspace["generated_prompts"] = [
            prompt for prompt in workspace.get("generated_prompts", [])
            if prompt.get("scene_id") not in scene_ids
        ]
        for asset in workspace.get("assets", []):
            asset["associations"] = [
                association for association in asset.get("associations", [])
                if association.get("scene_id") not in scene_ids
            ]
        registry = workspace.setdefault("source_registry", {})
        registry["scene_mentions"] = []
        registry["entity_mapping_proposals"] = []
        return self.save(project_id, workspace)

    def update_scene_analysis(self, project_id: str, scene_id: str, changes: dict) -> dict:
        workspace = self.load(project_id)
        scene = next((item for item in workspace.get("scenes", []) if item.get("scene_id") == scene_id), None)
        if not scene:
            raise ValueError("Scene not found")
        allowed = {
            "resolved_title", "summary", "narrative_goal", "conflict", "emotional_shift",
            "continuity_notes", "characters", "props", "special_terms", "revision_alignment_status",
        }
        for key in allowed:
            if key in changes:
                scene[key] = changes[key]
        if scene.get("revision_alignment_status") == "needs_review" or "revision_alignment_status" in changes:
            scene["script_revision_id"] = workspace.get("active_script_revision_id")
            scene["target_script_revision_id"] = workspace.get("active_script_revision_id")
            scene["script_change_affected"] = False
            scene["revision_alignment_status"] = changes.get("revision_alignment_status", "current")
        scene["analysis_updated_at"] = datetime.now(timezone.utc).isoformat()
        return self.save(project_id, workspace)

    def apply_ai_analysis(self, project_id: str, result: dict, *, source_run_id: str | None = None) -> dict:
        """Normalize agent JSON into workspace records with stable local IDs."""
        workspace = self.load(project_id)
        if source_run_id and any(item.get("source_run_id") == source_run_id for item in workspace.get("analysis_history", [])):
            return workspace
        source_scenes = workspace.get("scenes", [])
        scenes_by_number = {
            int(scene.get("scene_number", index)): dict(scene)
            for index, scene in enumerate(source_scenes, start=1)
        }
        for index, source in enumerate(result.get("scenes", []), start=1):
            source_number = source.get("source_scene_number", index)
            try:
                authoritative = source_scenes[int(source_number) - 1]
            except (TypeError, ValueError, IndexError):
                continue
            resolved_title = authoritative.get("resolved_title") or authoritative.get("title", f"Scene {index}")
            resolution_status = authoritative.get("location_resolution_status", "explicit")
            continuation_scene_id = authoritative.get("continuation_of_scene_id")
            continuation_number = authoritative.get("continuation_of_source_scene_number")
            agent_continuation_number = source.get("continuation_of_source_scene_number")
            if agent_continuation_number is not None:
                try:
                    previous = source_scenes[int(agent_continuation_number) - 1]
                    if int(agent_continuation_number) < int(authoritative.get("scene_number", index)):
                        resolved_title = previous.get("resolved_title") or previous.get("title", resolved_title)
                        resolution_status = "resolved_from_previous"
                        continuation_scene_id = previous.get("scene_id")
                        continuation_number = previous.get("scene_number", agent_continuation_number)
                except (TypeError, ValueError, IndexError):
                    pass
            elif resolution_status == "unresolved_continuation" and source.get("resolved_scene_title"):
                resolved_title = source["resolved_scene_title"]
            scenes_by_number[int(authoritative.get("scene_number", index))] = {
                "scene_id": authoritative.get("scene_id", str(uuid.uuid4())),
                "episode": authoritative.get("episode", 1),
                "scene_number": authoritative.get("scene_number", index),
                "title": authoritative.get("title", f"Scene {index}"),
                "source_title": authoritative.get("source_title", authoritative.get("title", f"Scene {index}")),
                "resolved_title": resolved_title,
                "location_resolution_status": resolution_status,
                "continuation_of_scene_id": continuation_scene_id,
                "continuation_of_source_scene_number": continuation_number,
                "summary": source.get("summary", ""),
                "script_revision_id": workspace.get("active_script_revision_id"),
                "target_script_revision_id": workspace.get("active_script_revision_id"),
                "script_change_affected": False,
                "revision_alignment_status": "current",
                "narrative_goal": source.get("narrative_goal", ""),
                "conflict": source.get("conflict", ""),
                "emotional_shift": source.get("emotional_shift", ""),
                "continuity_notes": source.get("continuity_notes", ""),
                "characters": source.get("characters", []),
                "props": source.get("props", []),
                "special_terms": source.get("special_terms", []),
                "source_text": authoritative.get("source_text", ""),
                "dialogue_lines": authoritative.get("dialogue_lines", []),
                # Shot design is a separate downstream workflow.
                "shots": [],
            }
        scenes = [scenes_by_number[number] for number in sorted(scenes_by_number)]
        if source_scenes:
            workspace["scenes"] = scenes
        for item in result.get("knowledge", []):
            workspace["knowledge"].append({"knowledge_id": str(uuid.uuid4()), "title": item.get("title", "AI analysis"), "content": item.get("content", ""), "kind": item.get("kind", "general"), "tags": item.get("tags", []), "asset_ids": [], "source_run_id": source_run_id})
        registry = workspace.setdefault("source_registry", {})
        proposals = registry.setdefault("entity_mapping_proposals", [])
        for item in result.get("entity_mapping_proposals", []):
            proposals.append({
                "proposal_id": f"mapping_{uuid.uuid4().hex}",
                "entity_type": item.get("entity_type"),
                "proposed_entity_label": item.get("proposed_entity_label", ""),
                "variants": item.get("variants", []),
                "confidence": item.get("confidence", 0),
                "rationale": item.get("rationale", ""),
                "status": "accepted_with_analysis",
                "source_run_id": source_run_id,
            })
        workspace.setdefault("analysis_history", []).append({
            "analysis_id": f"analysis_{uuid.uuid4().hex}",
            "source_run_id": source_run_id,
            "script_revision_id": workspace.get("active_script_revision_id"),
            "applied_at": datetime.now(timezone.utc).isoformat(),
            "scene_count": len(result.get("scenes", [])),
            "knowledge_count": len(result.get("knowledge", [])),
            "mapping_count": len(result.get("entity_mapping_proposals", [])),
        })
        return self.save(project_id, workspace)

    def apply_shot_design(self, project_id: str, result: dict, *, source_run_id: str | None = None) -> dict:
        """Normalize shot-design agent JSON into per-scene shot plans and batch groupings."""
        workspace = self.load(project_id)
        scenes_by_number = {
            int(scene.get("scene_number", index)): scene
            for index, scene in enumerate(workspace.get("scenes", []), start=1)
        }
        shots_by_scene: dict[int, list[dict]] = {}
        for index, source in enumerate(result.get("shots", []), start=1):
            try:
                scene_number = int(source.get("source_scene_number", 0))
            except (TypeError, ValueError):
                continue
            if scene_number not in scenes_by_number:
                continue
            camera_movement = str(source.get("camera_movement", "") or "")
            shot_size = str(source.get("shot_size", "") or "")
            try:
                duration = float(source.get("duration_seconds", 5) or 5)
            except (TypeError, ValueError):
                duration = 5.0
            shots_by_scene.setdefault(scene_number, []).append({
                "shot_id": str(uuid.uuid4()),
                "order": int(source.get("order", index) or index),
                "task": str(source.get("task", "") or ""),
                "shot_size": shot_size,
                "camera_position": str(source.get("camera_position", "") or ""),
                "camera_movement": camera_movement,
                # Legacy single-field camera kept for the template prompt generator.
                "camera": camera_movement or shot_size or "medium shot",
                "duration_seconds": duration,
                "description": str(source.get("description", "") or ""),
                "action_chain": str(source.get("action_chain", "") or ""),
                "opening_state": str(source.get("opening_state", "") or ""),
                "continuity_carrier": str(source.get("continuity_carrier", "") or ""),
                "dialogue_covered": list(source.get("dialogue_covered", []) or []),
                "vfx_markers": list(source.get("vfx_markers", []) or []),
                "source_run_id": source_run_id,
            })
        batches_by_scene: dict[int, list[dict]] = {}
        for source in result.get("batches", []):
            try:
                scene_number = int(source.get("source_scene_number", 0))
            except (TypeError, ValueError):
                continue
            if scene_number not in scenes_by_number:
                continue
            batches_by_scene.setdefault(scene_number, []).append({
                "batch_index": int(source.get("batch_index", 1) or 1),
                "shot_orders": [int(order) for order in (source.get("shot_orders", []) or [])],
                "estimated_seconds": float(source.get("estimated_seconds", 0) or 0),
            })
        for scene_number, scene in scenes_by_number.items():
            if scene_number not in shots_by_scene:
                continue
            scene["shots"] = sorted(shots_by_scene[scene_number], key=lambda item: item["order"])
            scene["batches"] = sorted(batches_by_scene.get(scene_number, []), key=lambda item: item["batch_index"])
        return self.save(project_id, workspace)

    def apply_batch_prompts(self, project_id: str, result: dict, *, source_run_id: str | None = None, model: str = "agent") -> dict:
        """Append agent-generated Batch prompts to the workspace prompt list."""
        workspace = self.load(project_id)
        scene_id_by_number = {
            int(scene.get("scene_number", index)): scene.get("scene_id")
            for index, scene in enumerate(workspace.get("scenes", []), start=1)
        }
        now = datetime.now(timezone.utc).isoformat()
        for source in result.get("batch_prompts", []):
            try:
                scene_number = int(source.get("source_scene_number", 0))
            except (TypeError, ValueError):
                scene_number = 0
            content = str(source.get("content", "") or "").strip()
            if not content:
                continue
            workspace["generated_prompts"].append({
                "prompt_id": str(uuid.uuid4()),
                "scene_id": scene_id_by_number.get(scene_number),
                "shot_id": None,
                "shot_orders": [int(order) for order in (source.get("shot_orders", []) or [])],
                "episode": int(source.get("episode", 1) or 1),
                "batch_index": int(source.get("batch_index", 1) or 1),
                "estimated_seconds": float(source.get("estimated_seconds", 0) or 0),
                "content": content,
                "metadata": source.get("metadata", {}) or {},
                "generation_count": 1,
                "model_used": model,
                "source_run_id": source_run_id,
                "generated_at": now,
                "annotation_id": None,
            })
        return self.save(project_id, workspace)

    def replace_prompt_content(self, project_id: str, prompt_id: str, content: str, model: str) -> dict:
        workspace = self.load(project_id)
        prompt = next((item for item in workspace["generated_prompts"] if item["prompt_id"] == prompt_id), None)
        if not prompt:
            raise ValueError("Prompt not found")
        prompt["content"] = content.strip()
        prompt["model_used"] = model
        return self.save(project_id, workspace)

    def add_knowledge(self, project_id: str, title: str, content: str, tags: list[str], kind: str = "general", asset_ids: list[str] | None = None) -> dict:
        workspace = self.load(project_id)
        valid_asset_ids = {asset["asset_id"] for asset in workspace["assets"]}
        item = {
            "knowledge_id": str(uuid.uuid4()),
            "title": title.strip(),
            "content": content.strip(),
            "kind": kind,
            "tags": [tag.strip() for tag in tags if tag.strip()],
            "asset_ids": [asset_id for asset_id in (asset_ids or []) if asset_id in valid_asset_ids],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        workspace["knowledge"].append(item)
        self.save(project_id, workspace)
        return item

    @staticmethod
    def _relevance_score(item: dict, source: str) -> int:
        source_lower = source.lower()
        score = 0
        for term in [item.get("title", ""), *item.get("tags", [])]:
            term = term.strip().lower()
            if len(term) >= 2 and term in source_lower:
                score += 8
        for term in re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9_'-]{3,}", item.get("content", "")):
            if term.lower() in source_lower:
                score += 1
        return score

    def knowledge_context(self, project_id: str, focus: str = "") -> tuple[list[dict], list[dict]]:
        """Return every knowledge entry in relevance order plus its linked assets."""
        workspace = self.load(project_id)
        entries = list(workspace["knowledge"])
        entries.sort(key=lambda item: (self._relevance_score(item, focus), item.get("created_at", "")), reverse=True)
        by_id = {asset["asset_id"]: asset for asset in workspace["assets"]}
        linked_ids = {asset_id for item in entries for asset_id in item.get("asset_ids", [])}
        linked_assets = [by_id[asset_id] for asset_id in linked_ids if asset_id in by_id]
        return entries, linked_assets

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
            "associations": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        workspace["assets"].append(item)
        self.save(project_id, workspace)
        return item

    def add_asset_association(self, project_id: str, asset_id: str, association: dict) -> dict:
        workspace = self.load(project_id)
        asset = next((item for item in workspace["assets"] if item["asset_id"] == asset_id), None)
        if not asset:
            raise ValueError("Asset not found")
        start = association.get("episode_start")
        end = association.get("episode_end")
        if start and end and end < start:
            raise ValueError("Episode end must not be before episode start")
        if association.get("scene_id") and not any(scene["scene_id"] == association["scene_id"] for scene in workspace["scenes"]):
            raise ValueError("Scene not found")
        if association.get("knowledge_id") and not any(item["knowledge_id"] == association["knowledge_id"] for item in workspace["knowledge"]):
            raise ValueError("Knowledge entry not found")
        record = {
            "association_id": str(uuid.uuid4()),
            "episode_start": start,
            "episode_end": end,
            "scene_id": association.get("scene_id"),
            "knowledge_id": association.get("knowledge_id"),
            "entity_type": association.get("entity_type", "asset"),
            "entity_title": association.get("entity_title", "").strip(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        asset.setdefault("associations", []).append(record)
        self.save(project_id, workspace)
        return record

    def remove_asset_association(self, project_id: str, asset_id: str, association_id: str) -> None:
        workspace = self.load(project_id)
        asset = next((item for item in workspace["assets"] if item["asset_id"] == asset_id), None)
        if not asset:
            raise ValueError("Asset not found")
        before = len(asset.get("associations", []))
        asset["associations"] = [item for item in asset.get("associations", []) if item["association_id"] != association_id]
        if len(asset["associations"]) == before:
            raise ValueError("Asset association not found")
        self.save(project_id, workspace)

    def update_asset_association(self, project_id: str, asset_id: str, association_id: str, association: dict) -> dict:
        workspace = self.load(project_id)
        asset = next((item for item in workspace["assets"] if item["asset_id"] == asset_id), None)
        if not asset:
            raise ValueError("Asset not found")
        record = next((item for item in asset.get("associations", []) if item["association_id"] == association_id), None)
        if not record:
            raise ValueError("Asset association not found")
        start, end = association.get("episode_start"), association.get("episode_end")
        if start and end and end < start:
            raise ValueError("Episode end must not be before episode start")
        if association.get("scene_id") and not any(scene["scene_id"] == association["scene_id"] for scene in workspace["scenes"]):
            raise ValueError("Scene not found")
        if association.get("knowledge_id") and not any(item["knowledge_id"] == association["knowledge_id"] for item in workspace["knowledge"]):
            raise ValueError("Knowledge entry not found")
        record.update({
            "episode_start": start,
            "episode_end": end,
            "scene_id": association.get("scene_id"),
            "knowledge_id": association.get("knowledge_id"),
            "entity_type": association.get("entity_type", "asset"),
            "entity_title": association.get("entity_title", "").strip(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        self.save(project_id, workspace)
        return record

    def asset_catalog(self, project_id: str) -> dict:
        workspace = self.load(project_id)
        episodes = sorted({scene.get("episode", 1) for scene in workspace["scenes"]})
        return {
            "episodes": episodes,
            "scenes": [{"scene_id": scene["scene_id"], "episode": scene.get("episode", 1), "scene_number": scene.get("scene_number", 1), "title": scene.get("title", "")} for scene in workspace["scenes"]],
            "knowledge": [{"knowledge_id": item["knowledge_id"], "kind": item.get("kind", "general"), "title": item["title"]} for item in workspace["knowledge"]],
        }

    # ==================== VFX Reference Library (project level) ====================

    _VFX_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

    def _vfx_assets_dir(self, project_id: str) -> Path:
        return self._project_dir(project_id) / "vfx-assets"

    def vfx_import_dir(self, project_id: str, run_id: str) -> Path:
        return self._project_dir(project_id) / "vfx-imports" / run_id

    def list_vfx_references(self, project_id: str) -> list[dict]:
        return list(self.load(project_id).get("vfx_references", []))

    def add_vfx_reference(
        self,
        project_id: str,
        source_path: Path,
        filename: str,
        media_type: str,
        name: str,
        description: str,
        *,
        fx_family: str = "",
        category: str = "custom",
        exclude: str = "",
        source: str = "manual",
    ) -> dict:
        name = name.strip()
        description = description.strip()
        if not name:
            raise ValueError("Reference name is required")
        if len(name) > 180:
            raise ValueError("Reference name is too long")
        if len(description) > 20000:
            raise ValueError("Reference description is too long")
        extension = Path(filename).suffix.lower()
        if extension not in self._VFX_IMAGE_EXTENSIONS:
            raise ValueError("Only PNG, JPG, or WEBP images are supported VFX references")
        workspace = self.load(project_id)
        target_dir = self._vfx_assets_dir(project_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        reference_id = str(uuid.uuid4())
        target = target_dir / f"{reference_id}{extension}"
        shutil.copyfile(source_path, target)
        item = {
            "reference_id": reference_id,
            "name": name,
            "description": description,
            "fx_family": str(fx_family or "").strip(),
            "category": str(category or "custom").strip() or "custom",
            "exclude": str(exclude or "").strip(),
            "filename": filename,
            "media_type": media_type,
            "size_bytes": target.stat().st_size,
            "source": source,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        workspace.setdefault("vfx_references", []).append(item)
        self.save(project_id, workspace)
        return item

    def delete_vfx_reference(self, project_id: str, reference_id: str) -> bool:
        workspace = self.load(project_id)
        references = workspace.get("vfx_references", [])
        item = next((entry for entry in references if entry.get("reference_id") == reference_id), None)
        if not item:
            return False
        workspace["vfx_references"] = [entry for entry in references if entry.get("reference_id") != reference_id]
        self.save(project_id, workspace)
        for path in self._vfx_assets_dir(project_id).glob(f"{reference_id}.*"):
            path.unlink(missing_ok=True)
        return True

    def get_vfx_reference_path(self, project_id: str, reference_id: str) -> tuple[dict, Path] | None:
        workspace = self.load(project_id)
        item = next((entry for entry in workspace.get("vfx_references", []) if entry.get("reference_id") == reference_id), None)
        if not item:
            return None
        matches = list(self._vfx_assets_dir(project_id).glob(f"{reference_id}.*"))
        return (item, matches[0]) if matches else None

    def vfx_reference_context(self, project_id: str) -> str:
        references = self.load(project_id).get("vfx_references", [])
        if not references:
            return ""
        lines = ["PROJECT VFX REFERENCES (project-specific; prefer these over general library candidates when they cover the same effect):"]
        for item in references:
            family = item.get("fx_family") or "(no tag)"
            lines.append(f"- {item['name']} [{item.get('category', 'custom')}] {family}: {item.get('description', '')}")
            if item.get("exclude"):
                lines.append(f"  exclude: {item['exclude']}")
        return "\n".join(lines)

    def apply_vfx_import(self, project_id: str, result: dict, *, source_run_id: str | None = None) -> dict:
        """Materialize agent-parsed entries from an extracted import archive."""
        if not source_run_id:
            raise ValueError("A VFX import apply requires its source run")
        extracted_root = self.vfx_import_dir(project_id, source_run_id)
        if not extracted_root.is_dir():
            raise ValueError("The imported archive was already cleaned up; upload it again")
        workspace = self.load(project_id)
        existing_files = {Path(entry.get("filename", "")).name for entry in workspace.get("vfx_references", [])}
        created = 0
        for entry in result.get("entries", []):
            if not isinstance(entry, dict):
                continue
            file_path = str(entry.get("file", "") or "")
            candidate = Path(file_path)
            if not file_path or candidate.is_absolute() or ".." in candidate.parts:
                continue
            source = (extracted_root / candidate).resolve()
            try:
                source.relative_to(extracted_root.resolve())
            except ValueError:
                continue
            if not source.is_file() or source.suffix.lower() not in self._VFX_IMAGE_EXTENSIONS:
                continue
            if source.name in existing_files:
                continue  # never duplicate an identical uploaded file
            self.add_vfx_reference(
                project_id,
                source,
                source.name,
                mimetypes.guess_type(source.name)[0] or "application/octet-stream",
                str(entry.get("name", "") or source.stem),
                str(entry.get("description", "") or ""),
                fx_family=str(entry.get("fx_family", "") or ""),
                category=str(entry.get("category", "") or "imported"),
                exclude=str(entry.get("exclude", "") or ""),
                source="import",
            )
            existing_files.add(source.name)
            created += 1
        shutil.rmtree(extracted_root, ignore_errors=True)
        return self.load(project_id)

    @staticmethod
    def _asset_matches_scope(asset: dict, scenes: list[dict], knowledge_ids: set[str]) -> bool:
        scene_ids = {scene["scene_id"] for scene in scenes}
        episodes = {scene.get("episode", 1) for scene in scenes}
        for association in asset.get("associations", []):
            if association.get("scene_id") in scene_ids or association.get("knowledge_id") in knowledge_ids:
                return True
            start, end = association.get("episode_start"), association.get("episode_end")
            if start is not None and any(start <= episode <= (end or start) for episode in episodes):
                return True
        return False

    def scope_resources(self, project_id: str, episode_numbers: set[int], scene_ids: set[str]) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
        workspace = self.load(project_id)
        scenes = [scene for scene in workspace["scenes"] if scene["scene_id"] in scene_ids or scene.get("episode", 1) in episode_numbers]
        if not scenes:
            raise ValueError("No scenes matched the selected episodes or scenes")
        focus = "\n".join(f"{scene.get('title', '')}\n{scene.get('source_text', scene.get('summary', ''))}" for scene in scenes)
        knowledge = [item for item in workspace["knowledge"] if self._relevance_score(item, focus) > 0]
        knowledge_ids = {item["knowledge_id"] for item in knowledge}
        assets = [asset for asset in workspace["assets"] if self._asset_matches_scope(asset, scenes, knowledge_ids) or any(asset["asset_id"] in item.get("asset_ids", []) for item in knowledge)]
        prompts = [prompt for prompt in workspace["generated_prompts"] if prompt.get("scene_id") in {scene["scene_id"] for scene in scenes}]
        return scenes, knowledge, assets, prompts

    def get_asset_path(self, project_id: str, asset_id: str) -> tuple[dict, Path] | None:
        workspace = self.load(project_id)
        asset = next((item for item in workspace["assets"] if item["asset_id"] == asset_id), None)
        if not asset:
            return None
        matches = list((self._project_dir(project_id) / "assets").glob(f"{asset_id}.*"))
        return (asset, matches[0]) if matches else None

    def generate_prompt(self, project_id: str, scene_id: str, shot_id: str | None = None) -> dict:
        workspace = self.load(project_id)
        project = project_service.get_project(project_id)
        config = project.config if project else {}
        language = project_working_language(config)
        production = config.get("production", {})
        scene = next((item for item in workspace["scenes"] if item["scene_id"] == scene_id), None)
        if not scene:
            raise ValueError("Scene not found")
        if not scene.get("shots"):
            raise ValueError("Run shot design before generating prompts")
        shot = next((item for item in scene["shots"] if item["shot_id"] == shot_id), None) if shot_id else scene["shots"][0]
        if not shot:
            raise ValueError("Shot not found")

        script_source = scene.get("source_text") or scene["summary"]
        knowledge_entries, linked_assets = self.knowledge_context(project_id, f"{scene['title']}\n{script_source}\n{shot['description']}")
        knowledge = "\n\n".join(
            f"[{item.get('kind', 'general')}] {item['title']}\nTags: {', '.join(item['tags']) or 'none'}\n{item['content']}"
            for item in knowledge_entries
        )
        asset_map = {asset["asset_id"]: asset for asset in workspace["assets"]}
        selected_assets = {asset["asset_id"] for asset in linked_assets}
        for asset in workspace["assets"]:
            if asset["filename"].lower() in script_source.lower():
                selected_assets.add(asset["asset_id"])
        asset_names = ", ".join(asset_map[asset_id]["filename"] for asset_id in selected_assets if asset_id in asset_map)
        if language == "zh-CN":
            parts = [
                f"为《{workspace['script'].get('title') or '本项目'}》生成电影感镜头。",
                f"剧本原文（权威来源，高于所有知识）：\n{script_source}",
                f"场景：{scene['title']}。{scene['summary']}",
                f"镜头：{shot['description']}",
                "台词（必须逐字复制，不得增删或改写）：\n" + "\n".join(scene.get("dialogue_lines", [])) if scene.get("dialogue_lines") else "",
                f"摄影：{shot.get('camera', '中景')}；目标时长：{shot.get('duration_seconds', 5)} 秒。",
                f"项目制作配置：\n{json.dumps(production, ensure_ascii=False, indent=2)}",
                f"补充知识库（仅用于资产、角色细节、关系和连续性；与剧本冲突时忽略）：\n{knowledge}" if knowledge else "",
                f"知识库匹配参考资产：{asset_names}。" if asset_names else "",
                "用清晰的视觉连续性描述主体、动作、环境、光线、构图、运镜和电影氛围。角色名和台词必须逐字保持原文；场景与特殊名词应引用当前剧情位置的原始表述，可关联其他变体但不得覆盖原文。",
            ]
        else:
            parts = [
                f"Cinematic shot for {workspace['script'].get('title') or 'the project'}.",
                f"AUTHORITATIVE SCRIPT SOURCE (takes precedence over all knowledge):\n{script_source}",
                f"Scene: {scene['title']}. {scene['summary']}",
                f"Shot: {shot['description']}",
                "Dialogue (copy exactly; do not add, remove, or rewrite dialogue):\n" + "\n".join(scene.get("dialogue_lines", [])) if scene.get("dialogue_lines") else "",
                f"Camera: {shot.get('camera', 'medium shot')}; target duration: {shot.get('duration_seconds', 5)} seconds.",
                f"PROJECT PRODUCTION CONFIGURATION:\n{json.dumps(production, ensure_ascii=False, indent=2)}",
                f"SUPPLEMENTARY KNOWLEDGE BASE (use for assets, character details, relationships, and story continuity; ignore any conflict with the script source):\n{knowledge}" if knowledge else "",
                f"KB-MATCHED REFERENCE ASSETS: {asset_names}." if asset_names else "",
                "Describe subject, action, environment, lighting, composition, camera movement, and cinematic mood with clear visual continuity. Character names and dialogue must remain exact. Use the scene and special-term wording from this source occurrence; related variants may be mapped but never overwrite the source.",
            ]
        prompt = "\n".join(part for part in parts if part)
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

    def _markdown(self, title: str, sections: list[tuple[str, str]]) -> str:
        body = [f"# {title}", ""]
        for heading, content in sections:
            body.extend([f"## {heading}", "", content.strip(), ""])
        return "\n".join(body).strip() + "\n"

    def script_markdown(self, project_id: str) -> str:
        script = self.load(project_id)["script"]
        zh = self._working_language(project_id) == "zh-CN"
        label = "剧本" if zh else "Script"
        return self._markdown(script.get("title") or label, [(label, script.get("content") or "")])

    def knowledge_markdown(self, project_id: str, ids: set[str] | None = None) -> str:
        workspace = self.load(project_id)
        zh = self._working_language(project_id) == "zh-CN"
        entries = workspace["knowledge"]
        selected = [item for item in entries if ids is None or item["knowledge_id"] in ids]
        assets = {asset["asset_id"]: asset["filename"] for asset in workspace["assets"]}
        sections = [
            (item["title"], "\n".join(part for part in [
                f"{'类型' if zh else 'Type'}: {item.get('kind', 'general')}",
                item["content"],
                f"{'标签' if zh else 'Tags'}: {', '.join(item['tags']) or ('无' if zh else 'none')}",
                f"{'关联资产' if zh else 'Linked assets'}: {', '.join(assets[asset_id] for asset_id in item.get('asset_ids', []) if asset_id in assets)}" if item.get("asset_ids") else "",
            ] if part))
            for item in selected
        ]
        title = "知识库" if zh else "Knowledge Base"
        return self._markdown(title, sections or [(title, "暂无条目。" if zh else "No entries.")])

    def prompts_markdown(self, project_id: str, ids: set[str] | None = None) -> str:
        prompts = self.load(project_id)["generated_prompts"]
        zh = self._working_language(project_id) == "zh-CN"
        selected = [item for item in prompts if ids is None or item["prompt_id"] in ids]
        sections = [(f"第 {item['episode']} 集 / 镜头 {item['batch_index']}" if zh else f"Episode {item['episode']} / Shot {item['batch_index']}", item["content"]) for item in selected]
        title = "已生成提示词" if zh else "Generated Prompts"
        return self._markdown(title, sections or [(title, "暂无提示词。" if zh else "No prompts.")])

    @staticmethod
    def _working_language(project_id: str) -> str:
        project = project_service.get_project(project_id)
        return project_working_language(project.config if project else {})

    @staticmethod
    def asset_category(media_type: str) -> str:
        if media_type.startswith("image/"):
            return "images"
        if media_type.startswith("audio/"):
            return "audio"
        if media_type.startswith("video/"):
            return "video"
        if media_type.startswith(("application/", "text/")):
            return "documents"
        return "other"

    def create_project_archive(self, project_id: str, project_name: str) -> Path:
        workspace = self.load(project_id)
        zh = self._working_language(project_id) == "zh-CN"
        exports = self._project_dir(project_id) / "exports"
        exports.mkdir(parents=True, exist_ok=True)
        archive = exports / f"{self._safe_name(project_name)}-project.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
            package.writestr("README.md", self._markdown(project_name, [
                ("内容" if zh else "Contents", "本归档已按交付和审阅需求整理。" if zh else "This archive is organized for handoff and review."),
                ("项目" if zh else "Project", f"{'类型' if zh else 'Type'}: {project_name}\n{'导出时间' if zh else 'Exported'}: {datetime.now(timezone.utc).isoformat()}"),
            ]))
            package.writestr("scripts/script.md", self.script_markdown(project_id))
            package.writestr("knowledge-base/knowledge-base.md", self.knowledge_markdown(project_id))
            package.writestr("prompts/prompts.md", self.prompts_markdown(project_id))
            for prompt in workspace["generated_prompts"]:
                prompt_title = "已生成提示词" if zh else "Generated Prompt"
                prompt_label = "提示词" if zh else "Prompt"
                package.writestr(f"prompts/prompt-{prompt['prompt_id']}.md", self._markdown(prompt_title, [(prompt_label, prompt["content"])]))
            source_name = workspace["script"].get("source_path")
            if source_name:
                source = self._project_dir(project_id) / "scripts" / source_name
                if source.exists():
                    package.write(source, f"scripts/original/{Path(workspace['script'].get('source_filename', source.name)).name}")
            for asset in workspace["assets"]:
                result = self.get_asset_path(project_id, asset["asset_id"])
                if result:
                    _, path = result
                    package.write(path, f"assets/{self.asset_category(asset['media_type'])}/{Path(asset['filename']).name}")
        return archive

    def create_assets_archive(self, project_id: str, asset_ids: set[str]) -> Path:
        exports = self._project_dir(project_id) / "exports"
        exports.mkdir(parents=True, exist_ok=True)
        archive = exports / f"assets-{uuid.uuid4().hex[:8]}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
            for asset_id in asset_ids:
                result = self.get_asset_path(project_id, asset_id)
                if result:
                    asset, path = result
                    package.write(path, f"{self.asset_category(asset['media_type'])}/{Path(asset['filename']).name}")
        return archive

    def create_scope_archive(self, project_id: str, project_name: str, episode_numbers: set[int], scene_ids: set[str]) -> Path:
        scenes, knowledge, assets, prompts = self.scope_resources(project_id, episode_numbers, scene_ids)
        workspace = self.load(project_id)
        label = "-".join([*(f"ep{number}" for number in sorted(episode_numbers)), *(f"scene-{scene['scene_number']}" for scene in scenes)]) or "selection"
        exports = self._project_dir(project_id) / "exports"
        exports.mkdir(parents=True, exist_ok=True)
        archive = exports / f"{self._safe_name(project_name)}-{self._safe_name(label)}.zip"
        script_sections = [(f"Episode {scene.get('episode', 1)} / Scene {scene.get('scene_number', 1)}: {scene.get('title', '')}", scene.get("source_text") or scene.get("summary", "")) for scene in scenes]
        asset_names = {asset["asset_id"]: asset["filename"] for asset in workspace["assets"]}
        knowledge_sections = [(item["title"], "\n".join(part for part in [
            f"Type: {item.get('kind', 'general')}", item["content"], f"Tags: {', '.join(item['tags']) or 'none'}",
            f"Linked assets: {', '.join(asset_names[asset_id] for asset_id in item.get('asset_ids', []) if asset_id in asset_names)}" if item.get("asset_ids") else "",
        ] if part)) for item in knowledge]
        prompt_sections = [(f"Episode {item['episode']} / Shot {item['batch_index']}", item["content"]) for item in prompts]
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
            package.writestr("README.md", self._markdown(project_name, [("Scope", f"Episodes: {', '.join(map(str, sorted(episode_numbers))) or 'selected scenes'}\nScenes: {len(scenes)}")]))
            package.writestr("scripts/selected-script.md", self._markdown("Selected Script", script_sections))
            package.writestr("knowledge-base/related-knowledge.md", self._markdown("Related Knowledge", knowledge_sections or [("Related Knowledge", "No matching entries.")]))
            package.writestr("prompts/related-prompts.md", self._markdown("Related Prompts", prompt_sections or [("Related Prompts", "No generated prompts.")]))
            for prompt in prompts:
                package.writestr(f"prompts/prompt-{prompt['prompt_id']}.md", self._markdown("Generated Prompt", [("Prompt", prompt["content"])]))
            for asset in assets:
                result = self.get_asset_path(project_id, asset["asset_id"])
                if result:
                    _, path = result
                    package.write(path, f"assets/{self.asset_category(asset['media_type'])}/{Path(asset['filename']).name}")
        return archive

    @staticmethod
    def _safe_name(value: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-") or "project"


workspace_service = WorkspaceService()
