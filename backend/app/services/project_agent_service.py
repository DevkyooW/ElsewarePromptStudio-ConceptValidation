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
                "base_url": settings.ROUTER_ENDPOINT.rstrip("/"),
                "api_key": settings.ROUTER_API_KEY or "",
                "model": runtime.get("router_model") or settings.TIER_2_MODEL,
            }
        if selected == "openai":
            return {
                "id": "openai",
                "base_url": settings.OPENAI_BASE_URL.rstrip("/"),
                "api_key": settings.OPENAI_API_KEY or "",
                "model": runtime.get("openai_model") or settings.TIER_2_MODEL,
            }
        for provider in runtime.get("providers", []):
            if provider.get("id") == selected and provider.get("enabled", True):
                key_env = provider.get("api_key_env", "")
                return {
                    "id": selected,
                    "base_url": str(provider.get("base_url", "")).rstrip("/"),
                    "api_key": os.getenv(key_env, "") if key_env else "",
                    "model": str(provider.get("model", "")),
                }
        raise AgentProviderError(f"Unknown or disabled agent provider: {selected}")

    async def run_script_analysis(self, project_id: str, provider_id: str | None = None) -> dict[str, Any]:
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
        headers = {"Content-Type": "application/json"}
        if provider["api_key"]:
            headers["Authorization"] = f"Bearer {provider['api_key']}"
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                response = await client.post(f"{provider['base_url']}/chat/completions", json=payload, headers=headers)
            if response.status_code >= 400:
                raise AgentProviderError(f"{provider['id']} returned HTTP {response.status_code}")
            content = response.json()["choices"][0]["message"]["content"]
            result = self._parse_json(content)
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise AgentProviderError(f"Script Analysis provider request failed: {error}") from error

        run = {
            "run_id": f"agent_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "skill_id": "script-analysis",
            "provider_id": provider["id"],
            "model": provider["model"],
            "status": "completed",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "result": result,
        }
        workspace.setdefault("agent_runs", []).append(run)
        workspace_service.save(project_id, workspace)
        return run

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
        result = json.loads(cleaned)
        if not isinstance(result, dict) or not isinstance(result.get("scenes", []), list):
            raise ValueError("agent response did not match the Script Analysis output contract")
        return result


project_agent_service = ProjectAgentService()
