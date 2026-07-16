"""Provider-neutral, project-scoped agents with a small versioned Skill registry."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from ..core.config import settings
from ..core.config_manager import config_manager
from .workspace_service import workspace_service

logger = logging.getLogger(__name__)


class AgentProviderError(RuntimeError):
    pass


class ProjectAgentService:
    """Run safe Skills against a project's business data, never its host filesystem."""

    def __init__(self) -> None:
        self.skills_dir = Path("skills")

    def list_skills(self) -> list[dict[str, str]]:
        skills = []
        if not self.skills_dir.exists():
            return skills
        for path in sorted(self.skills_dir.glob("*/SKILL.md")):
            text = path.read_text(encoding="utf-8")
            title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.parent.name)
            skills.append({"id": path.parent.name, "title": title, "path": str(path)})
        return skills

    def _provider(self, provider_id: str | None) -> dict[str, str]:
        ai = config_manager.load_section("ai")
        runtime = ai.get("agent_runtime", {})
        selected = provider_id or runtime.get("default_provider", "router")
        if selected == "router":
            return {
                "id": "router",
                "protocol": settings.ROUTER_PROTOCOL,
                "base_url": settings.ROUTER_ENDPOINT.rstrip("/"),
                "api_key": settings.ROUTER_API_KEY or "",
                "model": runtime.get("router_model") or settings.TIER_2_MODEL,
            }
        if selected == "openai":
            return {
                "id": "openai",
                "protocol": "openai",
                "base_url": settings.OPENAI_BASE_URL.rstrip("/"),
                "api_key": settings.OPENAI_API_KEY or "",
                "model": runtime.get("openai_model") or settings.TIER_2_MODEL,
            }
        for provider in runtime.get("providers", []):
            if provider.get("id") == selected and provider.get("enabled", True):
                key_env = provider.get("api_key_env", "")
                return {
                    "id": selected,
                    "protocol": str(provider.get("protocol", "openai")),
                    "base_url": str(provider.get("base_url", "")).rstrip("/"),
                    "api_key": os.getenv(key_env, "") if key_env else "",
                    "model": str(provider.get("model", "")),
                }
        raise AgentProviderError(f"Unknown or disabled agent provider: {selected}")

    async def run_script_analysis(self, project_id: str, provider_id: str | None = None, engine: str = "native") -> dict[str, Any]:
        workspace = workspace_service.load(project_id)
        script = workspace["script"].get("content", "").strip()
        if not script:
            raise ValueError("Save a script before starting the Script Analysis skill")
        provider = self._provider(provider_id)
        if not provider["base_url"] or not provider["model"]:
            raise AgentProviderError("The selected provider requires a base URL and model")

        skill_path = self.skills_dir / "script-analysis" / "SKILL.md"
        skill = skill_path.read_text(encoding="utf-8") if skill_path.exists() else ""
        system = (
            "You are Elseware's script analysis agent. Return JSON only with keys "
            "scenes (array) and knowledge (array). Each scene needs title, summary, "
            "and shots (array of description, camera, duration_seconds). Each knowledge "
            "item needs title, content, tags. Do not invent production facts not supported "
            "by the script.\n\n" + skill
        )
        payload = {
            "model": provider["model"],
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": f"Project script:\n{script}"},
            ],
        }
        try:
            if engine == "opencode":
                result = await self._run_opencode(project_id, provider, system, script)
            else:
                content = await self._complete(provider, system, script, payload)
                result = self._parse_json(content)
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"Script Analysis provider request failed: {error}") from error

        run = {
            "run_id": f"agent_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "engine": engine,
            "model": provider["model"],
            "status": "completed",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "result": result,
        }
        workspace.setdefault("agent_runs", []).append(run)
        workspace_service.save(project_id, workspace)
        return run

    async def _run_opencode(self, project_id: str, provider: dict[str, str], system: str, script: str) -> dict[str, Any]:
        """Call a pre-isolated OpenCode Server and inject only system-owned model config."""
        ai = config_manager.load_section("ai")
        runtime = ai.get("agent_runtime", {})
        if "opencode" not in runtime.get("engines", []):
            raise AgentProviderError("OpenCode engine is disabled in system settings")
        template = runtime.get("opencode_server_url_template", "")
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

    async def _complete(self, provider: dict[str, str], system: str, script: str, openai_payload: dict[str, Any]) -> str:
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
            return "".join(block.get("text", "") for block in response.json().get("content", []) if block.get("type") == "text")
        if provider["api_key"]:
            headers["Authorization"] = f"Bearer {provider['api_key']}"
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(f"{provider['base_url']}/chat/completions", json=openai_payload, headers=headers)
        if response.status_code >= 400:
            raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
        return response.json()["choices"][0]["message"]["content"]

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
        result = json.loads(cleaned)
        if not isinstance(result, dict) or not isinstance(result.get("scenes", []), list):
            raise ValueError("agent response did not match the Script Analysis output contract")
        return result


project_agent_service = ProjectAgentService()
