"""Provider-neutral, project-scoped agents with a small versioned Skill registry."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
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
from .user_service import user_service
from .workspace_service import workspace_service

logger = logging.getLogger(__name__)


class AgentProviderError(RuntimeError):
    pass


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

    def _model_connection(self) -> dict[str, str]:
        """Return the only model connection Agent engines are allowed to use."""
        ai = config_manager.load_section("ai")
        connection = ai.get("model_connection") or ai.get("router", {})
        mode = str(connection.get("mode", "9router"))
        configured_endpoint = str(connection.get("endpoint", settings.ROUTER_ENDPOINT)).rstrip("/")
        # Settings may use localhost for host/browser access. Containers reach
        # the same managed 9router through the deployment-only service address.
        runtime_endpoint = os.getenv("ROUTER_ENDPOINT", "").rstrip("/") if mode == "9router" else ""
        return {
            "id": mode,
            "protocol": str(connection.get("protocol", settings.ROUTER_PROTOCOL)),
            "base_url": runtime_endpoint or configured_endpoint,
            "api_key": str(connection.get("api_key") or settings.ROUTER_API_KEY or ""),
            "model": str(ai.get("model_tiers", {}).get("tier_2", {}).get("model") or settings.TIER_2_MODEL),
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
        scene_numbers: list[int] | None = None,
        manual_conversation: bool = False,
        prompt: str = "",
    ) -> dict[str, Any]:
        engine = self.selected_engine()
        provider = self._model_connection()
        language, contract_text, contract = project_contract_service.render(project_id)
        skill = skill_runtime_service.load("script-analysis", stage="script_breakdown")
        run = {
            "run_id": f"agent_{uuid.uuid4().hex}",
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "skill_snapshot": skill.snapshot(),
            "skill_context_snapshot": skill.prompt_context(),
            "contract_snapshot": contract,
            "contract_text_snapshot": contract_text,
            "script_revision_id": contract.get("active_script_revision_id"),
            "created_by": created_by,
            "run_type": "manual_scene_refinement" if manual_conversation else "scene_analysis",
            "scene_numbers": sorted(set(scene_numbers or [])),
            "conversation_messages": ([{"role": "user", "content": prompt.strip(), "at": datetime.now(timezone.utc).isoformat()}] if prompt.strip() else []),
            "status": "running",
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
        task.add_done_callback(lambda _task: self._tasks.pop(key, None))

    def continue_conversation(self, project_id: str, run_id: str, prompt: str) -> dict[str, Any]:
        run = self.get_run(project_id, run_id)
        if not run:
            raise ValueError("Agent run not found")
        if run.get("run_type") != "manual_scene_refinement":
            raise ValueError("Only a manual refinement conversation accepts messages")
        if run.get("status") == "running":
            raise ValueError("Wait for the current Agent turn to finish")
        now = datetime.now(timezone.utc).isoformat()
        run.setdefault("conversation_messages", []).append({"role": "user", "content": prompt.strip(), "at": now})
        run.setdefault("output", []).append({"at": now, "content": f"\n[user]\n{prompt.strip()}\n"})
        run["status"] = "running"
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
            run["finished_at"] = now
            run.setdefault("output", []).append({"at": now, "content": "[system] Agent run terminated."})
            agent_run_store.save(project_id, run)
        return run

    def delete_run(self, project_id: str, run_id: str) -> bool:
        self.cancel_run(project_id, run_id)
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
        provider = self._model_connection()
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
        source_scenes = workspace_service._build_scenes(script) if revision else workspace.get("scenes", [])
        target_numbers = {int(item) for item in (scene_numbers or []) if int(item) > 0}
        source_map = "\n\n".join(
            f"SOURCE SCENE {index}\n{scene.get('source_text', '')}"
            for index, scene in enumerate(source_scenes, start=1)
            if not target_numbers or index in target_numbers
        )
        source_registry = workspace_service._build_source_registry(script_revision_id, source_scenes) if revision else workspace.get("source_registry", {})
        source_registry_text = json.dumps(source_registry, ensure_ascii=False, indent=2)
        user_prompt = (
            f"Project script:\n{script}\n\nAUTHORITATIVE SOURCE SCENE MAP:\n{source_map}\n\n"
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

    async def refine_prompt(self, project_id: str, prompt: str) -> tuple[str, str]:
        provider = self._model_connection()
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

    async def _run_opencode(self, provider: dict[str, str], system: str, prompt: str, *, structured: bool = True, external_run_id: str | None = None) -> dict[str, Any] | str:
        """Execute a task through the isolated official OpenCode SDK Runner."""
        agents = config_manager.load_section("agents")
        opencode = agents.get("opencode", {})
        if not opencode.get("enabled", False):
            raise AgentProviderError("OpenCode engine is disabled in system settings")
        runner_url = str(opencode.get("runner_url", "http://opencode-runner:4095")).rstrip("/")
        timeout = float(opencode.get("request_timeout_seconds", 600))
        schema = {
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
        } if structured else None
        body = {
            "provider": provider,
            "title": "Elseware Scene Analysis" if structured else "Elseware Prompt Refinement",
            "system": system,
            "prompt": prompt,
            "schema": schema,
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
        result = response.json().get("result")
        if structured and not isinstance(result, dict):
            raise AgentProviderError("OpenCode did not return validated structured output")
        if not structured and not isinstance(result, str):
            raise AgentProviderError("OpenCode did not return text output")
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
        if provider["protocol"] == "anthropic":
            if provider["api_key"]:
                headers["x-api-key"] = provider["api_key"]
            headers["anthropic-version"] = "2023-06-01"
            base = provider["base_url"].rstrip("/")
            url = f"{base}/messages" if base.endswith("/v1") else f"{base}/v1/messages"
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
            content = "".join(block.get("text", "") for block in response.json().get("content", []) if block.get("type") == "text")
            on_chunk(content)
            return content
        if provider["api_key"]:
            headers["Authorization"] = f"Bearer {provider['api_key']}"
        payload = {**openai_payload, "stream": True}
        chunks: list[str] = []
        async with httpx.AsyncClient(timeout=90) as client:
            async with client.stream("POST", f"{provider['base_url']}/chat/completions", json=payload, headers=headers) as response:
                if response.status_code >= 400:
                    raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0].get("delta", {}).get("content", "")
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    if delta:
                        chunks.append(delta)
                        on_chunk(delta)
        return "".join(chunks)

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
        result = json.loads(cleaned)
        if not isinstance(result, dict) or not isinstance(result.get("scenes", []), list):
            raise ValueError("agent response did not match the Script Analysis output contract")
        return result


project_agent_service = ProjectAgentService()
