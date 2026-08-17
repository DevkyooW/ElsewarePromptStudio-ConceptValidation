"""Provider-neutral, project-scoped agents with a small versioned Skill registry."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from ..core.config import settings
from ..core.config_manager import config_manager
from ..models.user import UserRole
from .agent_run_store import agent_run_store
from .project_contract_service import project_contract_service
from .project_service import project_service
from .skill_runtime_service import skill_runtime_service
from .vfx_library_service import vfx_library_service
from .user_service import user_service
from .workspace_service import workspace_service
from .llm_usage_service import llm_usage_service

logger = logging.getLogger(__name__)


class AgentProviderError(RuntimeError):
    pass


SCENE_ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_scene_number": {"type": "integer", "minimum": 1},
                    "title": {"type": "string"},
                    "resolved_scene_title": {"type": "string"},
                    "continuation_of_source_scene_number": {
                        "anyOf": [
                            {"type": "integer", "minimum": 1},
                            {"type": "null"},
                        ]
                    },
                    "summary": {"type": "string"},
                    "narrative_goal": {"type": "string"},
                    "conflict": {"type": "string"},
                    "emotional_shift": {"type": "string"},
                    "continuity_notes": {"type": "string"},
                    "characters": {"type": "array", "items": {"type": "string"}},
                    "props": {"type": "array", "items": {"type": "string"}},
                    "special_terms": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "source_scene_number", "title", "resolved_scene_title",
                    "continuation_of_source_scene_number", "summary", "narrative_goal",
                    "conflict", "emotional_shift", "continuity_notes", "characters",
                    "props", "special_terms"
                ],
                "additionalProperties": False,
            },
        },
        "knowledge": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "kind": {"type": "string", "enum": ["general", "character", "relationship", "plot", "asset", "setting", "style"]},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "content", "kind", "tags"],
                "additionalProperties": False,
            },
        },
        "entity_mapping_proposals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "entity_type": {"type": "string", "enum": ["scene", "special_term"]},
                    "proposed_entity_label": {"type": "string"},
                    "variants": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "rationale": {"type": "string"},
                },
                "required": ["entity_type", "proposed_entity_label", "variants", "confidence", "rationale"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["scenes", "knowledge", "entity_mapping_proposals"],
    "additionalProperties": False,
}

SHOT_DESIGN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "shots": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_scene_number": {"type": "integer", "minimum": 1},
                    "order": {"type": "integer", "minimum": 1},
                    "task": {"type": "string"},
                    "shot_size": {"type": "string"},
                    "camera_position": {"type": "string"},
                    "camera_movement": {"type": "string"},
                    "duration_seconds": {"type": "number", "exclusiveMinimum": 0, "maximum": 30},
                    "description": {"type": "string"},
                    "action_chain": {"type": "string"},
                    "opening_state": {"type": "string"},
                    "continuity_carrier": {"type": "string"},
                    "dialogue_covered": {"type": "array", "items": {"type": "string"}},
                    "vfx_markers": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "source_scene_number", "order", "task", "shot_size", "camera_position",
                    "camera_movement", "duration_seconds", "description", "action_chain",
                    "opening_state", "continuity_carrier", "dialogue_covered", "vfx_markers"
                ],
                "additionalProperties": False,
            },
        },
        "batches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_scene_number": {"type": "integer", "minimum": 1},
                    "batch_index": {"type": "integer", "minimum": 1},
                    "shot_orders": {"type": "array", "items": {"type": "integer", "minimum": 1}},
                    "estimated_seconds": {"type": "number", "minimum": 0},
                },
                "required": ["source_scene_number", "batch_index", "shot_orders", "estimated_seconds"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["shots", "batches"],
    "additionalProperties": False,
}

PROMPT_GENERATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "batch_prompts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_scene_number": {"type": "integer", "minimum": 1},
                    "episode": {"type": "integer", "minimum": 1},
                    "batch_index": {"type": "integer", "minimum": 1},
                    "shot_orders": {"type": "array", "items": {"type": "integer", "minimum": 1}},
                    "estimated_seconds": {"type": "number", "minimum": 0},
                    "content": {"type": "string", "minLength": 1},
                    "metadata": {
                        "type": "object",
                        "properties": {
                            "shot_count": {"type": "integer", "minimum": 0},
                            "dialogue_summary": {"type": "string"},
                            "characters": {"type": "string"},
                            "emotional_direction": {"type": "string"},
                            "scene": {"type": "string"},
                        },
                        "required": ["shot_count", "dialogue_summary", "characters", "emotional_direction", "scene"],
                        "additionalProperties": False,
                    },
                },
                "required": [
                    "source_scene_number", "episode", "batch_index", "shot_orders",
                    "estimated_seconds", "content", "metadata"
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["batch_prompts"],
    "additionalProperties": False,
}


VFX_IMPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "entries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "file": {"type": "string", "minLength": 1},
                    "name": {"type": "string", "minLength": 1, "maxLength": 180},
                    "description": {"type": "string", "maxLength": 20000},
                    "fx_family": {"type": "string", "maxLength": 120},
                    "category": {"type": "string", "maxLength": 80},
                    "exclude": {"type": "string", "maxLength": 2000},
                },
                "required": ["file", "name", "description", "fx_family", "category", "exclude"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["entries"],
    "additionalProperties": False,
}


class ProjectAgentService:
    """Run safe Skills against a project's business data, never its host filesystem."""

    def __init__(self) -> None:
        self.skills_dir = Path("skills")
        self._tasks: dict[tuple[str, str], asyncio.Task] = {}

    @staticmethod
    def _project_contract(project_id: str) -> tuple[str, str]:
        language, contract, _structured = project_contract_service.render(project_id)
        return language, contract

    def list_skills(self) -> list[dict[str, Any]]:
        return [
            {"id": item["skill_id"], "title": item["title"], "version": item["version"], "digest": item["digest"], "stages": item["stages"]}
            for item in skill_runtime_service.list()
        ]

    def _model_connection(self, user_id: str | None = None) -> dict[str, Any]:
        """Return the only model connection Agent engines are allowed to use."""
        ai = config_manager.load_section("ai")
        connection = ai.get("model_connection") or ai.get("router", {})
        account = user_service.get_by_id(user_id) if user_id else None
        preferences = account.preferences if account else {}
        personal_models = preferences.get("custom_provider_models") or {}
        personal_model = str(personal_models.get("tier_2") or personal_models.get("tier_1") or personal_models.get("tier_3") or "")
        personal_endpoint = str(preferences.get("custom_provider_endpoint") or "").rstrip("/")
        personal = bool(account and account.role != UserRole.ADMIN and preferences.get("ai_provider_mode") == "custom" and personal_endpoint and personal_model)
        mode = str(connection.get("mode", "9router"))
        configured_endpoint = str(connection.get("endpoint", settings.ROUTER_ENDPOINT)).rstrip("/")
        # Settings may use localhost for host/browser access. Containers reach
        # the same managed 9router through the deployment-only service address.
        runtime_endpoint = os.getenv("ROUTER_ENDPOINT", "").rstrip("/") if mode == "9router" else ""
        return {
            "id": str(preferences.get("custom_provider_name") or "personal") if personal else mode,
            "protocol": str(preferences.get("custom_provider_protocol") or "openai-chat") if personal else str(connection.get("protocol", settings.ROUTER_PROTOCOL)),
            "base_url": personal_endpoint if personal else runtime_endpoint or configured_endpoint,
            "use_full_endpoint": bool(preferences.get("custom_provider_use_full_endpoint", False)) if personal else bool(connection.get("use_full_endpoint", False)),
            "api_key": str(preferences.get("custom_provider_api_key") or "") if personal else str(connection.get("api_key") or settings.ROUTER_API_KEY or ""),
            "model": personal_model if personal else str(ai.get("model_tiers", {}).get("tier_2", {}).get("model") or settings.TIER_2_MODEL),
            "user_id": user_id or "",
        }

    def available_engines(self) -> list[dict[str, str]]:
        agents = config_manager.load_section("agents")
        engines = []
        for engine_id, label, key in [
            ("native", "Elseware native", "native"),
            ("opencode", "OpenCode", "opencode"),
        ]:
            if agents.get(key, {}).get("enabled", False):
                engines.append({"id": engine_id, "label": label})
        return engines

    def _model_connection_for_run(self, project_id: str, run_id: str | None) -> dict[str, str]:
        run = self.get_run(project_id, run_id) if run_id else None
        return self._model_connection(run.get("created_by") if run else None)

    def selected_engine(self) -> str:
        """Return the single system-selected engine; never silently fall back."""
        agents = config_manager.load_section("agents")
        engine = str(agents.get("preferred_engine", "opencode"))
        key = "claude_code" if engine == "claude-code" else engine
        if engine not in {"opencode", "claude-code", "native"}:
            raise AgentProviderError(f"Unknown preferred Agent engine: {engine}")
        if not agents.get(key, {}).get("enabled", False):
            raise AgentProviderError(f"The preferred Agent engine '{engine}' is disabled in system settings")
        return engine

    def start_run(
        self,
        project_id: str,
        created_by: str,
        *,
        skill_id: str = "script-analysis",
        stage: str | None = None,
        run_type: str | None = None,
        scene_numbers: list[int] | None = None,
        scene_ids: list[str] | None = None,
        manual_conversation: bool = False,
        prompt: str = "",
    ) -> dict[str, Any]:
        engine = self.selected_engine()
        provider = self._model_connection(created_by)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        language, contract_text, contract = project_contract_service.render(project_id)
        skill = skill_runtime_service.load(skill_id, stage=stage)
        resolved_run_type = run_type or ("manual_scene_refinement" if manual_conversation else "scene_analysis")
        run = {
            "run_id": f"agent_{uuid.uuid4().hex}",
            "skill_id": skill_id,
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "skill_snapshot": skill.snapshot(),
            "skill_context_snapshot": skill.prompt_context(),
            "contract_snapshot": contract,
            "contract_text_snapshot": contract_text,
            "script_revision_id": contract.get("active_script_revision_id"),
            "created_by": created_by,
            "run_type": resolved_run_type,
            "scene_numbers": sorted(set(scene_numbers or [])),
            "scene_ids": sorted(set(scene_ids or [])),
            "conversation_messages": ([{"role": "user", "content": prompt.strip(), "at": datetime.now(timezone.utc).isoformat()}] if prompt.strip() else []),
            "status": "running",
            "progress": 5,
            "progress_message": "Agent task created",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "output": [
                {"at": datetime.now(timezone.utc).isoformat(), "content": "[system] 正在等待 Agent 引擎…" if language == "zh-CN" else "[system] Waiting for Agent engine..."},
                *([{"at": datetime.now(timezone.utc).isoformat(), "content": f"\n[user]\n{prompt.strip()}\n"}] if prompt.strip() else []),
            ],
        }
        agent_run_store.save(project_id, run)
        return run

    def register_task(self, project_id: str, run_id: str, task: asyncio.Task) -> None:
        key = (project_id, run_id)
        self._tasks[key] = task
        agent_run_store.update(project_id, run_id, lambda run: run.update({"progress": max(10, int(run.get("progress", 0))), "progress_message": "Agent is running"}))
        task.add_done_callback(lambda _task: self._tasks.pop(key, None))

    def continue_conversation(self, project_id: str, run_id: str, prompt: str) -> dict[str, Any]:
        run = self.get_run(project_id, run_id)
        if not run:
            raise ValueError("Agent run not found")
        if run.get("run_type") not in {"manual_scene_refinement", "script_revision_edit"}:
            raise ValueError("This Agent run does not accept conversation messages")
        if run.get("status") == "running":
            raise ValueError("Wait for the current Agent turn to finish")
        now = datetime.now(timezone.utc).isoformat()
        run.setdefault("conversation_messages", []).append({"role": "user", "content": prompt.strip(), "at": now})
        run.setdefault("output", []).append({"at": now, "content": f"\n[user]\n{prompt.strip()}\n"})
        run["status"] = "running"
        run["progress"] = 5
        run["progress_message"] = "Agent follow-up created"
        run.pop("finished_at", None)
        run.pop("error", None)
        agent_run_store.save(project_id, run)
        return run

    def cancel_run(self, project_id: str, run_id: str) -> dict[str, Any] | None:
        run = self.get_run(project_id, run_id)
        if not run:
            return None
        task = self._tasks.get((project_id, run_id))
        if task and not task.done():
            task.cancel()
        if run.get("engine") == "opencode":
            try:
                asyncio.get_running_loop().create_task(self._cancel_opencode_run(run_id))
            except RuntimeError:
                logger.warning("No running event loop available to notify OpenCode Runner about %s", run_id)
        if run.get("status") == "running":
            now = datetime.now(timezone.utc).isoformat()
            run["status"] = "cancelled"
            run["progress"] = 100
            run["progress_message"] = "Agent task cancelled"
            run["finished_at"] = now
            run.setdefault("output", []).append({"at": now, "content": "[system] Agent run terminated."})
            agent_run_store.save(project_id, run)
        return run

    def delete_run(self, project_id: str, run_id: str) -> bool:
        self.cancel_run(project_id, run_id)
        shutil.rmtree(workspace_service.vfx_import_dir(project_id, run_id), ignore_errors=True)
        return agent_run_store.delete(project_id, run_id)

    @staticmethod
    def purge_expired_runs() -> int:
        months = int(config_manager.load_section("agents").get("conversation_retention_months", 1))
        return agent_run_store.purge_expired(months)

    @staticmethod
    def _all_runs(project_id: str) -> list[dict[str, Any]]:
        stored = agent_run_store.list(project_id)
        known = {item.get("run_id") for item in stored}
        legacy = [
            item for item in workspace_service.load(project_id).get("agent_runs", [])
            if item.get("run_id") not in known
        ]
        return sorted([*stored, *legacy], key=lambda item: item.get("created_at", ""), reverse=True)

    @staticmethod
    def can_view_run(run: dict[str, Any], user_id: str, is_admin: bool) -> bool:
        return is_admin or bool(run.get("created_by") and run.get("created_by") == user_id)

    @staticmethod
    def _plan_summary(run: dict[str, Any]) -> dict[str, Any] | None:
        """Lightweight digest of the Agent's returned plan for task list previews."""
        result = run.get("result")
        if run.get("status") != "completed" or not isinstance(result, dict):
            return None
        run_type = run.get("run_type", "scene_analysis")
        if run_type == "vfx_import":
            return {"run_type": run_type, "entries": len(result.get("entries") or [])}
        if run_type == "shot_design":
            shots = result.get("shots") or []
            batches = result.get("batches") or []
            return {
                "run_type": run_type,
                "shots": len(shots),
                "batches": len(batches),
                "scenes": len({shot.get("source_scene_number") for shot in shots if isinstance(shot, dict)}),
            }
        if run_type == "prompt_generation":
            prompts = result.get("batch_prompts") or []
            return {
                "run_type": run_type,
                "batch_prompts": len(prompts),
                "estimated_seconds": sum(
                    float(item.get("estimated_seconds") or 0) for item in prompts if isinstance(item, dict)
                ),
                "scenes": len({item.get("source_scene_number") for item in prompts if isinstance(item, dict)}),
            }
        scenes = result.get("scenes") or []
        knowledge = result.get("knowledge") or []
        proposals = result.get("entity_mapping_proposals") or []
        return {
            "run_type": run_type,
            "scenes": len(scenes),
            "knowledge": len(knowledge),
            "entity_mapping_proposals": len(proposals),
        }

    @staticmethod
    def _creator_summary(user_id: str) -> dict[str, str] | None:
        creator = user_service.get_by_id(user_id)
        if not creator:
            return None
        return {
            "user_id": creator.user_id,
            "email": creator.email,
            "username": creator.username,
            "nickname": creator.nickname,
        }

    def list_runs_for_user(self, user_id: str, is_admin: bool, *, limit: int = 200) -> list[dict[str, Any]]:
        self.purge_expired_runs()
        projects = project_service.list_for_user(user_id, UserRole.ADMIN if is_admin else UserRole.MEMBER)
        items: list[dict[str, Any]] = []
        for project in projects:
            for stored_run in self._all_runs(project.project_id):
                if not self.can_view_run(stored_run, user_id, is_admin):
                    continue
                run = {
                    key: value for key, value in stored_run.items()
                    if key not in {"output", "result", "conversation_messages", "skill_context_snapshot", "contract_text_snapshot", "contract_snapshot"}
                }
                run["project_id"] = project.project_id
                run["project_name"] = project.name
                run["output_count"] = len(stored_run.get("output", []))
                run["plan"] = self._plan_summary(stored_run)
                if is_admin:
                    run["creator"] = self._creator_summary(str(stored_run.get("created_by", "")))
                items.append(run)
        items.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return items[:limit]

    def get_run_for_user(self, project_id: str, run_id: str, user_id: str, is_admin: bool) -> dict[str, Any] | None:
        project = project_service.get_project(project_id)
        if not project or (not is_admin and user_id not in project.members):
            return None
        run = self.get_run(project_id, run_id)
        if not run or not self.can_view_run(run, user_id, is_admin):
            return None
        result = dict(run)
        result["project_id"] = project_id
        result["project_name"] = project.name
        if is_admin:
            result["creator"] = self._creator_summary(str(run.get("created_by", "")))
        return result

    def get_run(self, project_id: str, run_id: str) -> dict[str, Any] | None:
        stored = agent_run_store.get(project_id, run_id)
        if stored:
            return stored
        return next((run for run in workspace_service.load(project_id).get("agent_runs", []) if run.get("run_id") == run_id), None)

    def append_output(self, project_id: str, run_id: str, content: str) -> None:
        if not content:
            return
        run = self.get_run(project_id, run_id)
        if not run:
            return
        output = run.setdefault("output", [])
        output.append({"at": datetime.now(timezone.utc).isoformat(), "content": content})
        run["progress"] = min(90, max(10, 10 + len(output) * 2))
        run["progress_message"] = "Receiving Agent output"
        # Keep stored terminal output useful without allowing an unbounded file.
        if len(output) > 2000:
            del output[:-2000]
        agent_run_store.save(project_id, run)

    def finish_run(self, project_id: str, run_id: str, *, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        run = self.get_run(project_id, run_id)
        if not run:
            return
        if run.get("status") == "cancelled":
            return
        run["status"] = "failed" if error else "completed"
        run["progress"] = 100
        run["progress_message"] = "Agent task failed" if error else "Agent task completed"
        run["finished_at"] = datetime.now(timezone.utc).isoformat()
        if result is not None:
            run["result"] = result
            if run.get("run_type") == "manual_scene_refinement":
                assistant_content = json.dumps(result, ensure_ascii=False, indent=2)
                run.setdefault("conversation_messages", []).append({
                    "role": "assistant",
                    "content": assistant_content,
                    "at": datetime.now(timezone.utc).isoformat(),
                })
                run.setdefault("output", []).append({
                    "at": datetime.now(timezone.utc).isoformat(),
                    "content": f"\n[assistant]\n{assistant_content}\n",
                })
        if error:
            run["error"] = error
            run.setdefault("output", []).append({"at": datetime.now(timezone.utc).isoformat(), "content": f"[error] {error}"})
        else:
            language, _contract = self._project_contract(project_id)
            message = "[system] 运行已完成。" if language == "zh-CN" else "[system] Run completed."
            run.setdefault("output", []).append({"at": datetime.now(timezone.utc).isoformat(), "content": message})
        agent_run_store.save(project_id, run)

    def mark_applied(self, project_id: str, run_id: str, applied_by: str) -> dict[str, Any] | None:
        run = self.get_run(project_id, run_id)
        if not run:
            return None
        run["applied_at"] = datetime.now(timezone.utc).isoformat()
        run["applied_by"] = applied_by
        agent_run_store.save(project_id, run)
        return run

    def recover_interrupted_runs(self) -> int:
        """Mark pre-restart in-flight jobs as recoverable failures instead of leaving phantom runs."""
        recovered = 0
        for project_id in agent_run_store.project_ids():
            for run in agent_run_store.list(project_id):
                if run.get("status") != "running":
                    continue
                run["status"] = "failed"
                run["progress"] = 100
                run["progress_message"] = "Agent task interrupted"
                run["finished_at"] = datetime.now(timezone.utc).isoformat()
                run["error"] = "Agent process was interrupted by a service restart. The persisted conversation is available; start a new run to retry."
                run.setdefault("output", []).append({"at": run["finished_at"], "content": f"[error] {run['error']}"})
                agent_run_store.save(project_id, run)
                recovered += 1
        return recovered

    async def run_script_analysis(
        self,
        project_id: str,
        engine: str | None = None,
        on_output: Callable[[str], None] | None = None,
        *,
        script_revision_id: str | None = None,
        skill_context: str | None = None,
        contract_text: str | None = None,
        working_language: str | None = None,
        scene_numbers: list[int] | None = None,
        user_instruction: str = "",
        conversation_history: list[dict[str, Any]] | None = None,
        run_id: str | None = None,
        semantic_breakdown: bool = False,
        script_revision_edit: bool = False,
    ) -> dict[str, Any]:
        engine = engine or self.selected_engine()
        emit = on_output or (lambda _content: None)
        current_language, current_contract, _contract_snapshot = project_contract_service.render(project_id)
        language = working_language or current_language
        project_contract = contract_text or current_contract
        emit("[system] 正在加载剧本、知识库和关联资产…" if language == "zh-CN" else "[system] Loading script, knowledge base, and linked assets...")
        workspace = workspace_service.load(project_id)
        revision = next(
            (item for item in workspace.get("script_revisions", []) if item.get("revision_id") == script_revision_id),
            None,
        ) if script_revision_id else None
        script = (revision or workspace["script"]).get("content", "").strip()
        if not script:
            raise ValueError("Save a script before starting the Script Analysis skill")
        provider = self._model_connection_for_run(project_id, run_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        selected_engine = self.selected_engine()
        if engine != selected_engine:
            raise AgentProviderError(f"The system-selected Agent engine is '{selected_engine}', not '{engine}'")

        emit(f"[system] 已连接 {provider['id']}，使用模型 {provider['model']}。" if language == "zh-CN" else f"[system] Connected to {provider['id']} using model {provider['model']}.")

        skill = skill_runtime_service.load("script-analysis", stage="script_breakdown")
        resolved_skill_context = skill_context or skill.prompt_context()
        knowledge_entries, linked_assets = workspace_service.knowledge_context(project_id, script)
        knowledge_context = "\n\n".join(
            f"[{item.get('kind', 'general')}] {item['title']}\nTags: {', '.join(item['tags']) or 'none'}\n{item['content']}"
            for item in knowledge_entries
        )
        asset_context = ", ".join(asset["filename"] for asset in linked_assets)
        system = (
            "You are Elseware's script analysis agent. Return JSON only with keys "
            "scenes (array), knowledge (array), and entity_mapping_proposals (array). Each scene needs source_scene_number, title, summary, "
            "narrative_goal, conflict, emotional_shift, continuity_notes, characters, props, and special_terms. "
            "Do not design shots in this workflow. If a source title means 'continue from above', 'same as previous', "
            "or an equivalent expression, keep that exact title and resolve resolved_scene_title from the preceding source scene. Each knowledge "
            "item needs title, content, tags. Each mapping proposal identifies a scene or special_term, "
            "lists exact source variants, and explains why they may represent one entity; proposals never rewrite source text. "
            "The project script is authoritative. Use the "
            "knowledge base only to resolve assets, character details, relationships, and "
            "continuity; if it conflicts with or is uncertain against the script, follow the "
            "script and do not invent facts.\n\n"
            f"PROJECT KNOWLEDGE BASE:\n{knowledge_context or 'No knowledge entries.'}\n\n"
            f"KB-LINKED ASSETS: {asset_context or 'None'}\n\n{project_contract}\n\n{resolved_skill_context}"
        )
        if script_revision_edit:
            system = (
                "You are Elseware's script revision editor. Follow the user's requested edits while preserving all unrelated source wording exactly. "
                "Return JSON only with revised_title, revised_script, and change_summary. revised_script must contain the complete script, not a patch. "
                "Never claim to save, activate, publish, or delete a script version; you only propose draft text.\n\n" + project_contract + "\n\n" + resolved_skill_context
            )
        elif semantic_breakdown:
            system = (
                "You are Elseware's semantic script-breakdown agent. Read the complete authoritative script and split it into episodes and scenes "
                "using headings plus narrative transitions. Return JSON only with keys scenes, knowledge, and entity_mapping_proposals. Every scene "
                "must contain source_scene_number, episode, scene_number, title, source_text, summary, narrative_goal, conflict, emotional_shift, continuity_notes, characters, "
                "props, and special_terms. source_text must be copied verbatim and contiguously from the script; never paraphrase dialogue or source wording. "
                "Do not design shots. Repair duplicate headings and incorrect numbering in episode/scene_number while retaining the exact original title. "
                "Number source_scene_number globally from 1, and number each episode's scene_number from 1.\n\n" + project_contract + "\n\n" + resolved_skill_context
            )
        source_scenes = [] if semantic_breakdown else (workspace_service._build_scenes(script) if revision else workspace.get("scenes", []))
        target_numbers = {int(item) for item in (scene_numbers or []) if int(item) > 0}
        source_map = "\n\n".join(
            f"SOURCE SCENE {index}\n{scene.get('source_text', '')}"
            for index, scene in enumerate(source_scenes, start=1)
            if not target_numbers or index in target_numbers
        )
        source_registry = workspace_service._build_source_registry(script_revision_id, source_scenes) if revision else workspace.get("source_registry", {})
        source_registry_text = json.dumps(source_registry, ensure_ascii=False, indent=2)
        user_prompt = (
            f"Project script:\n{script}\n\nAUTHORITATIVE SOURCE SCENE MAP:\n{source_map or 'Infer scene boundaries semantically from the complete script.'}\n\n"
            f"SOURCE FIDELITY REGISTRY (exact anchors and variant-preserving mentions):\n{source_registry_text}"
        )
        if target_numbers:
            user_prompt += f"\n\nAnalyze only source scene numbers: {sorted(target_numbers)}. Return no other scenes."
        if conversation_history:
            history_text = "\n\n".join(
                f"{item.get('role', 'user').upper()}: {item.get('content', '')}"
                for item in conversation_history[-12:]
            )
            user_prompt += f"\n\nPRIOR REFINEMENT CONVERSATION:\n{history_text}"
        if user_instruction.strip():
            user_prompt += f"\n\nUSER REFINEMENT INSTRUCTION (follow it within the source-fidelity red lines):\n{user_instruction.strip()}"
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            if engine == "opencode":
                emit("[system] OpenCode 会话已启动。" if language == "zh-CN" else "[system] OpenCode session started.")
                result = await self._run_opencode(provider, system, user_prompt, external_run_id=run_id)
            elif engine == "claude-code":
                raise AgentProviderError(
                    "Claude Code engine requires its isolated runner integration before it can execute project Skills"
                )
            else:
                emit("[system] 正在发送模型请求，以下为流式输出。" if language == "zh-CN" else "[system] Sending model request. Streaming output follows.")
                content = await self._complete(provider, system, user_prompt, payload, emit)
                result = self._parse_json(content)
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"Script Analysis provider request failed: {error}") from error

        return {
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "result": result,
        }

    async def run_shot_design(
        self,
        project_id: str,
        engine: str | None = None,
        on_output: Callable[[str], None] | None = None,
        *,
        skill_context: str | None = None,
        contract_text: str | None = None,
        working_language: str | None = None,
        scene_ids: list[str] | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        engine = engine or self.selected_engine()
        emit = on_output or (lambda _content: None)
        current_language, current_contract, _contract_snapshot = project_contract_service.render(project_id)
        language = working_language or current_language
        project_contract = contract_text or current_contract
        emit("[system] 正在加载场景分析和关联资产…" if language == "zh-CN" else "[system] Loading scene analysis and linked assets...")
        workspace = workspace_service.load(project_id)
        wanted = {item for item in (scene_ids or []) if item}
        scenes = [
            scene for scene in workspace.get("scenes", [])
            if (scene.get("summary") or scene.get("source_text")) and (not wanted or scene.get("scene_id") in wanted)
        ]
        if not scenes:
            raise ValueError("Run scene analysis before starting the Shot Design skill")
        provider = self._model_connection_for_run(project_id, run_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        selected_engine = self.selected_engine()
        if engine != selected_engine:
            raise AgentProviderError(f"The system-selected Agent engine is '{selected_engine}', not '{engine}'")
        emit(f"[system] 已连接 {provider['id']}，使用模型 {provider['model']}。" if language == "zh-CN" else f"[system] Connected to {provider['id']} using model {provider['model']}.")
        skill = skill_runtime_service.load("shot-design", stage="shot_design")
        resolved_skill_context = skill_context or skill.prompt_context()
        vfx_context = vfx_library_service.prompt_context()
        project_vfx_context = workspace_service.vfx_reference_context(project_id)
        combined_vfx_context = "\n\n".join(part for part in (vfx_context, project_vfx_context) if part)
        if combined_vfx_context:
            resolved_skill_context = f"{resolved_skill_context}\n\n{combined_vfx_context}"
        focus = "\n".join(scene.get("source_text") or scene.get("title", "") for scene in scenes)
        knowledge_entries, linked_assets = workspace_service.knowledge_context(project_id, focus)
        knowledge_context = "\n\n".join(
            f"[{item.get('kind', 'general')}] {item['title']}\nTags: {', '.join(item['tags']) or 'none'}\n{item['content']}"
            for item in knowledge_entries
        )
        asset_context = ", ".join(asset["filename"] for asset in linked_assets)
        system = (
            "You are Elseware's shot design agent. Return JSON only with keys shots (array) and batches (array). "
            "Each shot needs source_scene_number, order, task, shot_size, camera_position, camera_movement, duration_seconds, "
            "description, action_chain, opening_state, continuity_carrier, dialogue_covered, and vfx_markers. "
            "Each batch needs source_scene_number, batch_index, shot_orders, and estimated_seconds. "
            "Design executable shots per the Shot Design skill: one primary task and a duration budget per shot, closed action "
            "chains where each shot opens from the previous endpoint, camera position stated separately from body facing, gaze, "
            "and travel direction, absolute opening states, and no cross-shot references. Group shots into Batches of at most "
            "15 seconds (30 seconds when the project Seedance version is 2.5). Copy any dialogue into dialogue_covered verbatim "
            "in its original language. Do not write final 5-module prompts in this workflow. The project script is authoritative. "
            "Use the knowledge base only to resolve assets, character details, relationships, and continuity; if it conflicts "
            "with the script, follow the script and do not invent facts.\n\n"
            f"PROJECT KNOWLEDGE BASE:\n{knowledge_context or 'No knowledge entries.'}\n\n"
            f"KB-LINKED ASSETS: {asset_context or 'None'}\n\n{project_contract}\n\n{resolved_skill_context}"
        )
        scene_payload = json.dumps(
            [
                {
                    "scene_number": scene.get("scene_number"),
                    "episode": scene.get("episode", 1),
                    "title": scene.get("resolved_title") or scene.get("title", ""),
                    "summary": scene.get("summary", ""),
                    "narrative_goal": scene.get("narrative_goal", ""),
                    "conflict": scene.get("conflict", ""),
                    "emotional_shift": scene.get("emotional_shift", ""),
                    "continuity_notes": scene.get("continuity_notes", ""),
                    "characters": scene.get("characters", []),
                    "props": scene.get("props", []),
                    "special_terms": scene.get("special_terms", []),
                    "source_text": scene.get("source_text", ""),
                    "dialogue_lines": scene.get("dialogue_lines", []),
                }
                for scene in scenes
            ],
            ensure_ascii=False,
            indent=2,
        )
        user_prompt = (
            f"ANALYZED SOURCE SCENES TO DESIGN (JSON):\n{scene_payload}\n\n"
            "Design the shot plan for these scenes only. Number shots per scene starting at 1 and reference each scene by "
            "source_scene_number equal to its scene_number."
        )
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            if engine == "opencode":
                emit("[system] OpenCode 会话已启动。" if language == "zh-CN" else "[system] OpenCode session started.")
                result = await self._run_opencode(provider, system, user_prompt, schema=SHOT_DESIGN_SCHEMA, title="Elseware Shot Design", external_run_id=run_id)
            elif engine == "claude-code":
                raise AgentProviderError(
                    "Claude Code engine requires its isolated runner integration before it can execute project Skills"
                )
            else:
                emit("[system] 正在发送模型请求，以下为流式输出。" if language == "zh-CN" else "[system] Sending model request. Streaming output follows.")
                content = await self._complete(provider, system, user_prompt, payload, emit)
                result = self._parse_json(content, required_keys=("shots",))
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"Shot Design provider request failed: {error}") from error

        return {
            "skill_id": "shot-design",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "result": result,
        }

    async def run_prompt_generation(
        self,
        project_id: str,
        engine: str | None = None,
        on_output: Callable[[str], None] | None = None,
        *,
        skill_context: str | None = None,
        contract_text: str | None = None,
        working_language: str | None = None,
        scene_ids: list[str] | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        engine = engine or self.selected_engine()
        emit = on_output or (lambda _content: None)
        current_language, current_contract, _contract_snapshot = project_contract_service.render(project_id)
        language = working_language or current_language
        project_contract = contract_text or current_contract
        emit("[system] 正在加载镜头计划和关联资产…" if language == "zh-CN" else "[system] Loading shot plan and linked assets...")
        workspace = workspace_service.load(project_id)
        wanted = {item for item in (scene_ids or []) if item}
        scenes = [
            scene for scene in workspace.get("scenes", [])
            if scene.get("shots") and (not wanted or scene.get("scene_id") in wanted)
        ]
        if not scenes:
            raise ValueError("Run shot design before starting the Prompt Generation skill")
        provider = self._model_connection_for_run(project_id, run_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        selected_engine = self.selected_engine()
        if engine != selected_engine:
            raise AgentProviderError(f"The system-selected Agent engine is '{selected_engine}', not '{engine}'")
        emit(f"[system] 已连接 {provider['id']}，使用模型 {provider['model']}。" if language == "zh-CN" else f"[system] Connected to {provider['id']} using model {provider['model']}.")
        skill = skill_runtime_service.load("prompt-generation", stage="prompt_generation")
        resolved_skill_context = skill_context or skill.prompt_context()
        vfx_context = vfx_library_service.prompt_context()
        project_vfx_context = workspace_service.vfx_reference_context(project_id)
        combined_vfx_context = "\n\n".join(part for part in (vfx_context, project_vfx_context) if part)
        if combined_vfx_context:
            resolved_skill_context = f"{resolved_skill_context}\n\n{combined_vfx_context}"
        focus = "\n".join(scene.get("source_text") or scene.get("title", "") for scene in scenes)
        knowledge_entries, linked_assets = workspace_service.knowledge_context(project_id, focus)
        knowledge_context = "\n\n".join(
            f"[{item.get('kind', 'general')}] {item['title']}\nTags: {', '.join(item['tags']) or 'none'}\n{item['content']}"
            for item in knowledge_entries
        )
        asset_context = ", ".join(asset["filename"] for asset in linked_assets)
        system = (
            "You are Elseware's prompt generation agent. Return JSON only with key batch_prompts (array). Each item needs "
            "source_scene_number, episode, batch_index, shot_orders, estimated_seconds, content, and metadata with shot_count, "
            "dialogue_summary, characters, emotional_direction, and scene. Write each Batch as a standalone plain-text Seedance2 "
            "prompt with the five modules in order: base settings, sound, atmosphere and image quality, cinematography and color, "
            "storyboard content. Every Batch must be independently generatable: repeat identity, costume, location, spatial "
            "relationships, prop state, lighting, camera behavior, VFX behavior, and the required final pose absolutely; never "
            "write 'same as before' or reference another Batch or shot number. Keep each Batch at most 15 seconds (30 seconds "
            "when the project Seedance version is 2.5) with breathing space at head and tail. Copy dialogue verbatim in its "
            "original language. Every {FX:type} marker is immediately followed by a parenthetical visible description. The "
            "content field is plain text only: no markdown, no arrows, no emoji. The project script is authoritative. Use the "
            "knowledge base only to resolve assets, character details, relationships, and continuity; if it conflicts with the "
            "script, follow the script and do not invent facts.\n\n"
            f"PROJECT KNOWLEDGE BASE:\n{knowledge_context or 'No knowledge entries.'}\n\n"
            f"KB-LINKED ASSETS: {asset_context or 'None'}\n\n{project_contract}\n\n{resolved_skill_context}"
        )
        scene_payload = json.dumps(
            [
                {
                    "scene_number": scene.get("scene_number"),
                    "episode": scene.get("episode", 1),
                    "title": scene.get("resolved_title") or scene.get("title", ""),
                    "source_text": scene.get("source_text", ""),
                    "dialogue_lines": scene.get("dialogue_lines", []),
                    "shots": scene.get("shots", []),
                }
                for scene in scenes
            ],
            ensure_ascii=False,
            indent=2,
        )
        user_prompt = (
            f"SHOT PLAN TO RENDER INTO BATCH PROMPTS (JSON):\n{scene_payload}\n\n"
            "Render these shots into Batch prompts. Use each scene's proposed batches when present; otherwise group shots so "
            "each Batch stays within the duration limit. Reference each scene by source_scene_number equal to its scene_number."
        )
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            if engine == "opencode":
                emit("[system] OpenCode 会话已启动。" if language == "zh-CN" else "[system] OpenCode session started.")
                result = await self._run_opencode(provider, system, user_prompt, schema=PROMPT_GENERATION_SCHEMA, title="Elseware Prompt Generation", external_run_id=run_id)
            elif engine == "claude-code":
                raise AgentProviderError(
                    "Claude Code engine requires its isolated runner integration before it can execute project Skills"
                )
            else:
                emit("[system] 正在发送模型请求，以下为流式输出。" if language == "zh-CN" else "[system] Sending model request. Streaming output follows.")
                content = await self._complete(provider, system, user_prompt, payload, emit)
                result = self._parse_json(content, required_keys=("batch_prompts",))
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"Prompt Generation provider request failed: {error}") from error

        return {
            "skill_id": "prompt-generation",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "result": result,
        }

    async def run_vfx_import(
        self,
        project_id: str,
        *,
        manifest: list[dict[str, Any]],
        documents: list[dict[str, str]],
        engine: str | None = None,
        on_output: Callable[[str], None] | None = None,
        skill_context: str | None = None,
        working_language: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        engine = engine or self.selected_engine()
        emit = on_output or (lambda _content: None)
        current_language, _contract_text, _contract = project_contract_service.render(project_id)
        language = working_language or current_language
        provider = self._model_connection_for_run(project_id, run_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        selected_engine = self.selected_engine()
        if engine != selected_engine:
            raise AgentProviderError(f"The system-selected Agent engine is '{selected_engine}', not '{engine}'")
        emit(f"[system] 已连接 {provider['id']}，使用模型 {provider['model']}。" if language == "zh-CN" else f"[system] Connected to {provider['id']} using model {provider['model']}.")
        skill = skill_runtime_service.load("vfx-import", stage="vfx_import")
        resolved_skill_context = skill_context or skill.prompt_context()
        system = (
            "You are Elseware's VFX knowledge-base import agent. Return JSON only with key entries (array). "
            "Each item needs file, name, description, fx_family, category, and exclude. Map every image file "
            "in the manifest to exactly one reference entry; use the supplied documents to recover catalogued "
            "descriptions, FX families, categories, and exclusion rules, and derive conservative entries for "
            "uncatalogued images from their file names. Never invent files that are absent from the manifest.\n\n"
            f"{resolved_skill_context}"
        )
        manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2)
        document_text = "\n\n".join(f"DOCUMENT: {item['path']}\n{item['content']}" for item in documents) or "(none)"
        user_prompt = (
            f"IMAGE MANIFEST (relative paths inside the uploaded archive):\n{manifest_text}\n\n"
            f"ACCOMPANYING DOCUMENTS:\n{document_text}\n\n"
            "Produce one reference entry per manifest image."
        )
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            if engine == "opencode":
                emit("[system] OpenCode 会话已启动。" if language == "zh-CN" else "[system] OpenCode session started.")
                result = await self._run_opencode(provider, system, user_prompt, schema=VFX_IMPORT_SCHEMA, title="Elseware VFX Import", external_run_id=run_id)
            elif engine == "claude-code":
                raise AgentProviderError(
                    "Claude Code engine requires its isolated runner integration before it can execute project Skills"
                )
            else:
                emit("[system] 正在发送模型请求，以下为流式输出。" if language == "zh-CN" else "[system] Sending model request. Streaming output follows.")
                content = await self._complete(provider, system, user_prompt, payload, emit)
                result = self._parse_json(content, required_keys=("entries",))
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"VFX import provider request failed: {error}") from error

        return {
            "skill_id": "vfx-import",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "result": result,
        }

    async def refine_prompt(self, project_id: str, prompt: str) -> tuple[str, str]:
        provider = self._model_connection_for_run(project_id, run_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        _language, project_contract = self._project_contract(project_id)
        system = (
            "You refine cinematic video prompts using the project's production configuration. "
            "The script source is authoritative over knowledge. Return only the final prompt.\n\n"
            f"{project_contract}"
        )
        engine = self.selected_engine()
        if engine == "opencode":
            content = await self._run_opencode(provider, system, prompt, structured=False)
            if not isinstance(content, str):
                raise AgentProviderError("OpenCode returned structured data where a final prompt was expected")
        elif engine == "claude-code":
            raise AgentProviderError("Claude Code is selected but its isolated SDK Runner is not installed yet")
        else:
            content = await self._complete(provider, system, prompt, {"model": provider["model"], "temperature": 0.2, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}, lambda _chunk: None)
        return content, provider["model"]

    async def _run_opencode(self, provider: dict[str, Any], system: str, prompt: str, *, schema: dict[str, Any] | None = None, title: str | None = None, structured: bool = True, external_run_id: str | None = None) -> dict[str, Any] | str:
        """Execute a task through the isolated official OpenCode SDK Runner."""
        if provider.get("use_full_endpoint"):
            content = await self._complete(provider, system, prompt, {
                "model": provider["model"], "temperature": 0.2,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            }, lambda _chunk: None)
            if not structured:
                return content
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
            result = json.loads(cleaned)
            if not isinstance(result, dict):
                raise AgentProviderError("Full Endpoint returned non-object structured output")
            return result
        agents = config_manager.load_section("agents")
        opencode = agents.get("opencode", {})
        if not opencode.get("enabled", False):
            raise AgentProviderError("OpenCode engine is disabled in system settings")
        runner_url = str(opencode.get("runner_url", "http://opencode-runner:4095")).rstrip("/")
        timeout = float(opencode.get("request_timeout_seconds", 600))
        resolved_schema = (schema or SCENE_ANALYSIS_SCHEMA) if structured else None
        resolved_title = title or ("Elseware Scene Analysis" if structured else "Elseware Prompt Refinement")
        body = {
            "provider": provider,
            "title": resolved_title,
            "system": system,
            "prompt": prompt,
            "schema": resolved_schema,
            "external_run_id": external_run_id,
        }
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(f"{runner_url}/runs", json=body)
        except httpx.HTTPError as error:
            raise AgentProviderError(f"OpenCode Runner is unavailable: {error}") from error
        if response.status_code >= 400:
            detail = response.json().get("error", "OpenCode Runner request failed") if response.headers.get("content-type", "").startswith("application/json") else response.text
            raise AgentProviderError(f"OpenCode Runner returned HTTP {response.status_code}: {detail}")
        response_body = response.json()
        result = response_body.get("result")
        if structured and not isinstance(result, dict):
            raise AgentProviderError("OpenCode did not return validated structured output")
        if not structured and not isinstance(result, str):
            raise AgentProviderError("OpenCode did not return text output")
        usage = response_body.get("usage") or {}
        llm_usage_service.record(
            provider.get("user_id", ""),
            provider["model"],
            usage.get("input_tokens", usage.get("prompt_tokens", 0)),
            usage.get("output_tokens", usage.get("completion_tokens", 0)),
        )
        return result

    async def _cancel_opencode_run(self, run_id: str) -> None:
        agents = config_manager.load_section("agents")
        runner_url = str(agents.get("opencode", {}).get("runner_url", "http://opencode-runner:4095")).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.delete(f"{runner_url}/runs/{run_id}")
        except httpx.HTTPError:
            logger.warning("Unable to notify OpenCode Runner about cancellation for %s", run_id)

    async def _complete(self, provider: dict[str, str], system: str, script: str, openai_payload: dict[str, Any], on_chunk: Callable[[str], None]) -> str:
        headers = {"Content-Type": "application/json"}
        protocol = provider["protocol"]
        base = provider["base_url"].rstrip("/")
        if protocol == "anthropic":
            if provider["api_key"]:
                headers["x-api-key"] = provider["api_key"]
            headers["anthropic-version"] = "2023-06-01"
            url = base if provider.get("use_full_endpoint") else (f"{base}/messages" if base.endswith("/v1") else f"{base}/v1/messages")
            payload = {
                "model": provider["model"],
                "max_tokens": 4096,
                "temperature": 0.2,
                "system": system,
                "messages": [{"role": "user", "content": f"Project script:\n{script}"}],
            }
            async with httpx.AsyncClient(timeout=90) as client:
                response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
            body = response.json()
            content = "".join(block.get("text", "") for block in body.get("content", []) if block.get("type") == "text")
            usage = body.get("usage", {})
            llm_usage_service.record(provider.get("user_id", ""), provider["model"], usage.get("input_tokens", 0), usage.get("output_tokens", 0))
            on_chunk(content)
            return content
        if protocol == "gemini":
            if provider["api_key"]: headers["x-goog-api-key"] = provider["api_key"]
            model = provider["model"].removeprefix("models/")
            url = base if provider.get("use_full_endpoint") else (f"{base}/models/{model}:generateContent" if base.endswith("/v1beta") else f"{base}/v1beta/models/{model}:generateContent")
            payload = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": script}]}],
                       "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096}}
            async with httpx.AsyncClient(timeout=90) as client: response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400: raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
            body = response.json(); content = "".join(part.get("text", "") for candidate in body.get("candidates", []) for part in candidate.get("content", {}).get("parts", []))
            usage = body.get("usageMetadata", {})
            llm_usage_service.record(provider.get("user_id", ""), provider["model"], usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0))
            on_chunk(content); return content
        if provider["api_key"]:
            headers["Authorization"] = f"Bearer {provider['api_key']}"
        if protocol == "openai-responses":
            url = base if provider.get("use_full_endpoint") else (f"{base}/responses" if base.endswith("/v1") else f"{base}/v1/responses")
            payload = {"model": provider["model"], "instructions": system, "input": script, "max_output_tokens": 4096}
            async with httpx.AsyncClient(timeout=90) as client: response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400: raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
            body = response.json(); content = str(body.get("output_text") or "")
            if not content: content = "".join(item.get("text", "") for output in body.get("output", []) for item in output.get("content", []) if item.get("type") in {"output_text", "text"})
            usage = body.get("usage", {})
            llm_usage_service.record(provider.get("user_id", ""), provider["model"], usage.get("input_tokens", 0), usage.get("output_tokens", 0))
            on_chunk(content); return content
        payload = {**openai_payload, "stream": True}
        payload["stream_options"] = {"include_usage": True}
        chunks: list[str] = []
        usage: dict[str, int] = {}
        async with httpx.AsyncClient(timeout=90) as client:
            url = base if provider.get("use_full_endpoint") else (f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions")
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code >= 400:
                    raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        event = json.loads(data)
                        if event.get("usage"): usage = event["usage"]
                        delta = (event.get("choices") or [{}])[0].get("delta", {}).get("content", "")
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    if delta:
                        chunks.append(delta)
                        on_chunk(delta)
        llm_usage_service.record(provider.get("user_id", ""), provider["model"], usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
        return "".join(chunks)

    @staticmethod
    def _parse_json(content: str, *, required_keys: tuple[str, ...] = ("scenes",)) -> dict[str, Any]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
        result = json.loads(cleaned)
        if not isinstance(result, dict) or any(not isinstance(result.get(key, []), list) for key in required_keys):
            raise ValueError("agent response did not match the expected Skill output contract")
        return result


project_agent_service = ProjectAgentService()
