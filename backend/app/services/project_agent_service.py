"""Provider-neutral, project-scoped agents with a small versioned Skill registry."""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from ..core.config import settings
from ..core.config_manager import config_manager
from ..core.project_presets import project_working_language
from .project_service import project_service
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
        return {
            "id": str(connection.get("mode", "9router")),
            "protocol": str(connection.get("protocol", settings.ROUTER_PROTOCOL)),
            "base_url": str(connection.get("endpoint", settings.ROUTER_ENDPOINT)).rstrip("/"),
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

    def start_run(self, project_id: str, engine: str) -> dict[str, Any]:
        provider = self._model_connection()
        language, _contract = self._project_contract(project_id)
        run = {
            "run_id": f"agent_{uuid.uuid4().hex}",
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "status": "running",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "output": [{"at": datetime.now(timezone.utc).isoformat(), "content": "[system] 正在等待 Agent 引擎…" if language == "zh-CN" else "[system] Waiting for Agent engine..."}],
        }
        workspace = workspace_service.load(project_id)
        workspace.setdefault("agent_runs", []).append(run)
        workspace_service.save(project_id, workspace)
        return run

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

    async def run_script_analysis(self, project_id: str, engine: str = "native", on_output: Callable[[str], None] | None = None) -> dict[str, Any]:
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
        if engine not in {item["id"] for item in self.available_engines()}:
            raise AgentProviderError(f"{engine} engine is disabled in Agent Engines settings")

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
                result = await self._run_opencode(project_id, provider, system, user_prompt)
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
        content = await self._complete(provider, system, prompt, {"model": provider["model"], "temperature": 0.2, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}, lambda _chunk: None)
        return content, provider["model"]

    async def _run_opencode(self, project_id: str, provider: dict[str, str], system: str, script: str) -> dict[str, Any]:
        """Call a pre-isolated OpenCode Server and inject only system-owned model config."""
        agents = config_manager.load_section("agents")
        opencode = agents.get("opencode", {})
        if not opencode.get("enabled", False):
            raise AgentProviderError("OpenCode engine is disabled in system settings")
        template = opencode.get("opencode_server_url_template", "")
        if "{project_id}" not in template:
            raise AgentProviderError("OpenCode requires a per-project server URL template containing {project_id}")
        base = template.format(project_id=project_id).rstrip("/")
        provider_config = {
            "elseware": {
                "npm": "@ai-sdk/openai-compatible" if provider["protocol"] == "openai" else "@ai-sdk/anthropic",
                "name": "Elseware system connection",
                "options": {"baseURL": provider["base_url"], "apiKey": provider["api_key"]},
                "models": {provider["model"]: {"name": provider["model"]}},
            }
        }
        config = {
            "provider": provider_config,
            "model": f"elseware/{provider['model']}",
            "permission": {"bash": "deny", "edit": "deny", "write": "deny", "external_directory": "deny"},
        }
        schema = {
            "type": "object", "properties": {"scenes": {"type": "array"}, "knowledge": {"type": "array"}},
            "required": ["scenes", "knowledge"],
        }
        async with httpx.AsyncClient(timeout=120) as client:
            health = await client.get(f"{base}/global/health")
            if health.status_code >= 400:
                raise AgentProviderError(f"OpenCode server returned HTTP {health.status_code}")
            patched = await client.patch(f"{base}/config", json=config)
            if patched.status_code >= 400:
                raise AgentProviderError(f"OpenCode configuration was rejected (HTTP {patched.status_code})")
            session_response = await client.post(f"{base}/session", json={"title": "Elseware Script Analysis"})
            session_response.raise_for_status()
            session_data = session_response.json()
            session_id = session_data.get("id") or session_data.get("data", {}).get("id")
            if not session_id:
                raise AgentProviderError("OpenCode did not return a session id")
            message = await client.post(f"{base}/session/{session_id}/message", json={
                "system": system, "parts": [{"type": "text", "text": f"Project script:\n{script}"}],
                "format": {"type": "json_schema", "schema": schema},
            })
            message.raise_for_status()
        message_data = message.json()
        structured = message_data.get("info", {}).get("structured_output") or message_data.get("data", {}).get("info", {}).get("structured_output")
        if not isinstance(structured, dict):
            raise AgentProviderError("OpenCode did not return validated structured output")
        return structured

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
