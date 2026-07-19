"""Provider-neutral, project-scoped agents with a small versioned Skill registry."""

from __future__ import annotations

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
from ..core.project_presets import project_working_language
from ..models.user import UserRole
from .project_service import project_service
from .user_service import user_service
from .workspace_service import workspace_service

logger = logging.getLogger(__name__)


class AgentProviderError(RuntimeError):
    pass


class ProjectAgentService:
    """Run safe Skills against a project's business data, never its host filesystem."""

    def __init__(self) -> None:
        self.skills_dir = Path("skills")

    @staticmethod
    def _project_contract(project_id: str) -> tuple[str, str]:
        project = project_service.get_project(project_id)
        config = project.config if project else {}
        language = project_working_language(config)
        language_name = "Simplified Chinese" if language == "zh-CN" else "English"
        production = json.dumps(config.get("production", {}), ensure_ascii=False, indent=2)
        contract = (
            f"PROJECT WORKING LANGUAGE: {language_name}. Write every derived explanation, summary, "
            "knowledge description, shot description, camera note, and final prompt in that language.\n"
            "SOURCE-FIDELITY RED LINE: Treat character names, scene names/headings, dialogue, and "
            "story-specific or special terms as immutable source tokens. Copy them character-for-character "
            "from the script. Never translate, transliterate, normalize, abbreviate, paraphrase, or replace "
            "them with synonyms, even when the surrounding output uses another language. If unsure, quote "
            "the source spelling exactly or omit the claim.\n"
            f"PROJECT PRODUCTION CONFIGURATION:\n{production}"
        )
        return language, contract

    def list_skills(self) -> list[dict[str, str]]:
        skills = []
        if not self.skills_dir.exists():
            return skills
        for path in sorted(self.skills_dir.glob("*/SKILL.md")):
            text = path.read_text(encoding="utf-8")
            title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.parent.name)
            skills.append({"id": path.parent.name, "title": title, "path": str(path)})
        return skills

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

    def start_run(self, project_id: str, created_by: str) -> dict[str, Any]:
        engine = self.selected_engine()
        provider = self._model_connection()
        language, _contract = self._project_contract(project_id)
        run = {
            "run_id": f"agent_{uuid.uuid4().hex}",
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "created_by": created_by,
            "status": "running",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "output": [{"at": datetime.now(timezone.utc).isoformat(), "content": "[system] 正在等待 Agent 引擎…" if language == "zh-CN" else "[system] Waiting for Agent engine..."}],
        }
        workspace = workspace_service.load(project_id)
        workspace.setdefault("agent_runs", []).append(run)
        workspace_service.save(project_id, workspace)
        return run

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
        projects = project_service.list_for_user(user_id, UserRole.ADMIN if is_admin else UserRole.MEMBER)
        items: list[dict[str, Any]] = []
        for project in projects:
            workspace = workspace_service.load(project.project_id)
            for stored_run in workspace.get("agent_runs", []):
                if not self.can_view_run(stored_run, user_id, is_admin):
                    continue
                run = {key: value for key, value in stored_run.items() if key not in {"output", "result"}}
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
        workspace = workspace_service.load(project_id)
        return next((run for run in workspace.get("agent_runs", []) if run.get("run_id") == run_id), None)

    def append_output(self, project_id: str, run_id: str, content: str) -> None:
        if not content:
            return
        workspace = workspace_service.load(project_id)
        run = next((item for item in workspace.get("agent_runs", []) if item.get("run_id") == run_id), None)
        if not run:
            return
        output = run.setdefault("output", [])
        output.append({"at": datetime.now(timezone.utc).isoformat(), "content": content})
        # Keep stored terminal output useful without allowing an unbounded file.
        if len(output) > 2000:
            del output[:-2000]
        workspace_service.save(project_id, workspace)

    def finish_run(self, project_id: str, run_id: str, *, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        workspace = workspace_service.load(project_id)
        run = next((item for item in workspace.get("agent_runs", []) if item.get("run_id") == run_id), None)
        if not run:
            return
        run["status"] = "failed" if error else "completed"
        run["finished_at"] = datetime.now(timezone.utc).isoformat()
        if result is not None:
            run["result"] = result
        if error:
            run["error"] = error
            run.setdefault("output", []).append({"at": datetime.now(timezone.utc).isoformat(), "content": f"[error] {error}"})
        else:
            language, _contract = self._project_contract(project_id)
            message = "[system] 运行已完成。" if language == "zh-CN" else "[system] Run completed."
            run.setdefault("output", []).append({"at": datetime.now(timezone.utc).isoformat(), "content": message})
        workspace_service.save(project_id, workspace)

    async def run_script_analysis(self, project_id: str, engine: str | None = None, on_output: Callable[[str], None] | None = None) -> dict[str, Any]:
        engine = engine or self.selected_engine()
        emit = on_output or (lambda _content: None)
        language, project_contract = self._project_contract(project_id)
        emit("[system] 正在加载剧本、知识库和关联资产…" if language == "zh-CN" else "[system] Loading script, knowledge base, and linked assets...")
        workspace = workspace_service.load(project_id)
        script = workspace["script"].get("content", "").strip()
        if not script:
            raise ValueError("Save a script before starting the Script Analysis skill")
        provider = self._model_connection()
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("Configure the system model connection and tier 2 model first")
        selected_engine = self.selected_engine()
        if engine != selected_engine:
            raise AgentProviderError(f"The system-selected Agent engine is '{selected_engine}', not '{engine}'")

        emit(f"[system] 已连接 {provider['id']}，使用模型 {provider['model']}。" if language == "zh-CN" else f"[system] Connected to {provider['id']} using model {provider['model']}.")

        skill_path = self.skills_dir / "script-analysis" / "SKILL.md"
        skill = skill_path.read_text(encoding="utf-8") if skill_path.exists() else ""
        knowledge_entries, linked_assets = workspace_service.knowledge_context(project_id, script)
        knowledge_context = "\n\n".join(
            f"[{item.get('kind', 'general')}] {item['title']}\nTags: {', '.join(item['tags']) or 'none'}\n{item['content']}"
            for item in knowledge_entries
        )
        asset_context = ", ".join(asset["filename"] for asset in linked_assets)
        system = (
            "You are Elseware's script analysis agent. Return JSON only with keys "
            "scenes (array) and knowledge (array). Each scene needs source_scene_number, title, summary, "
            "and shots (array of description, camera, duration_seconds). Each knowledge "
            "item needs title, content, tags. The project script is authoritative. Use the "
            "knowledge base only to resolve assets, character details, relationships, and "
            "continuity; if it conflicts with or is uncertain against the script, follow the "
            "script and do not invent facts.\n\n"
            f"PROJECT KNOWLEDGE BASE:\n{knowledge_context or 'No knowledge entries.'}\n\n"
            f"KB-LINKED ASSETS: {asset_context or 'None'}\n\n{project_contract}\n\n{skill}"
        )
        source_map = "\n\n".join(
            f"SOURCE SCENE {index}\n{scene.get('source_text', '')}"
            for index, scene in enumerate(workspace.get("scenes", []), start=1)
        )
        user_prompt = f"Project script:\n{script}\n\nAUTHORITATIVE SOURCE SCENE MAP:\n{source_map}"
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
                result = await self._run_opencode(provider, system, user_prompt)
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

    async def _run_opencode(self, provider: dict[str, str], system: str, prompt: str, *, structured: bool = True) -> dict[str, Any] | str:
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
                            "summary": {"type": "string"},
                            "shots": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "description": {"type": "string"},
                                        "camera": {"type": "string"},
                                        "duration_seconds": {"type": "number", "minimum": 1},
                                    },
                                    "required": ["description", "camera", "duration_seconds"],
                                    "additionalProperties": False,
                                },
                            },
                        },
                        "required": ["source_scene_number", "title", "summary", "shots"],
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
            },
            "required": ["scenes", "knowledge"],
            "additionalProperties": False,
        } if structured else None
        body = {
            "provider": provider,
            "title": "Elseware Script Analysis" if structured else "Elseware Prompt Refinement",
            "system": system,
            "prompt": prompt,
            "schema": schema,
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
