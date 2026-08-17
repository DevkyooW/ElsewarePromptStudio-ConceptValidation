import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from backend.app.services.project_agent_service import AgentProviderError, ProjectAgentService
from backend.app.models.user import UserRole


class ProjectAgentServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.service = ProjectAgentService()

    def test_selected_engine_is_system_owned_and_does_not_fallback(self) -> None:
        with patch(
            "backend.app.services.project_agent_service.config_manager.load_section",
            return_value={"preferred_engine": "opencode", "opencode": {"enabled": False}},
        ):
            with self.assertRaisesRegex(AgentProviderError, "disabled"):
                self.service.selected_engine()

    def test_managed_9router_uses_deployment_endpoint_without_replacing_settings(self) -> None:
        ai = {
            "model_connection": {
                "mode": "9router",
                "protocol": "openai",
                "endpoint": "http://localhost:20128/v1",
                "api_key": "settings-key",
            },
            "model_tiers": {"tier_2": {"model": "test-model"}},
        }
        with (
            patch("backend.app.services.project_agent_service.config_manager.load_section", return_value=ai),
            patch.dict(os.environ, {"ROUTER_ENDPOINT": "http://9router:20128/v1"}),
        ):
            connection = self.service._model_connection()

        self.assertEqual(connection["base_url"], "http://9router:20128/v1")
        self.assertEqual(connection["api_key"], "settings-key")

    def test_personal_llm_connection_is_resolved_only_for_its_account(self) -> None:
        global_ai = {"model_connection": {"mode": "9router", "protocol": "openai-chat", "endpoint": "http://global/v1", "api_key": "global"}, "model_tiers": {"tier_2": {"model": "global-model"}}}
        accounts = {
            "user-a": SimpleNamespace(role=UserRole.MEMBER, preferences={"ai_provider_mode": "custom", "custom_provider_name": "A", "custom_provider_protocol": "gemini", "custom_provider_endpoint": "https://a.example", "custom_provider_api_key": "secret-a", "custom_provider_models": {"tier_2": "model-a"}}),
            "user-b": SimpleNamespace(role=UserRole.MEMBER, preferences={"ai_provider_mode": "custom", "custom_provider_name": "B", "custom_provider_protocol": "anthropic", "custom_provider_endpoint": "https://b.example", "custom_provider_api_key": "secret-b", "custom_provider_models": {"tier_2": "model-b"}}),
        }
        with (patch("backend.app.services.project_agent_service.config_manager.load_section", return_value=global_ai),
              patch("backend.app.services.project_agent_service.user_service.get_by_id", side_effect=lambda user_id: accounts.get(user_id))):
            a = self.service._model_connection("user-a")
            b = self.service._model_connection("user-b")
        self.assertEqual((a["api_key"], a["model"]), ("secret-a", "model-a"))
        self.assertEqual((b["api_key"], b["model"]), ("secret-b", "model-b"))
        self.assertNotEqual(a["api_key"], b["api_key"])

    def test_incomplete_personal_provider_falls_back_to_managed_router(self) -> None:
        global_ai = {"model_connection": {"mode": "9router", "protocol": "openai-chat", "endpoint": "http://global/v1", "api_key": "global"}, "model_tiers": {"tier_2": {"model": "global-model"}}}
        account = SimpleNamespace(role=UserRole.MEMBER, preferences={"ai_provider_mode": "custom", "custom_provider_endpoint": "", "custom_provider_models": {}})
        with (patch("backend.app.services.project_agent_service.config_manager.load_section", return_value=global_ai),
              patch("backend.app.services.project_agent_service.user_service.get_by_id", return_value=account),
              patch.dict(os.environ, {"ROUTER_ENDPOINT": "http://9router:20128/v1"})):
            connection = self.service._model_connection("user-a")

        self.assertEqual(connection["id"], "9router")
        self.assertEqual(connection["base_url"], "http://9router:20128/v1")
        self.assertEqual(connection["model"], "global-model")

    async def test_full_endpoint_is_used_without_protocol_suffix(self) -> None:
        requested_urls = []
        real_client = httpx.AsyncClient

        def handler(request: httpx.Request) -> httpx.Response:
            requested_urls.append(str(request.url))
            return httpx.Response(200, json={"output_text": "ok", "usage": {}})

        def client_factory(*args, **kwargs):
            return real_client(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))

        provider = {"id": "personal", "protocol": "openai-responses", "base_url": "https://example.com/nonstandard/generate", "api_key": "key", "model": "model", "user_id": "user-a", "use_full_endpoint": True}
        with patch("backend.app.services.project_agent_service.httpx.AsyncClient", side_effect=client_factory):
            result = await self.service._complete(provider, "system", "prompt", {}, lambda _chunk: None)

        self.assertEqual(result, "ok")
        self.assertEqual(requested_urls, ["https://example.com/nonstandard/generate"])

    async def test_opencode_adapter_sends_runtime_connection_to_runner(self) -> None:
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured.update(json.loads(request.content))
            return httpx.Response(200, json={"result": {"scenes": [], "knowledge": []}})

        real_client = httpx.AsyncClient

        def client_factory(*args, **kwargs):
            return real_client(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))

        agents = {
            "opencode": {
                "enabled": True,
                "runner_url": "http://opencode-runner:4095",
                "request_timeout_seconds": 60,
            }
        }
        provider = {
            "id": "9router",
            "protocol": "openai",
            "base_url": "http://9router:20128/v1",
            "api_key": "runtime-key",
            "model": "test-model",
        }
        with (
            patch("backend.app.services.project_agent_service.config_manager.load_section", return_value=agents),
            patch("backend.app.services.project_agent_service.httpx.AsyncClient", side_effect=client_factory),
        ):
            result = await self.service._run_opencode(provider, "system", "prompt")

        self.assertEqual(result, {"scenes": [], "knowledge": []})
        self.assertEqual(captured["provider"], provider)
        self.assertEqual(captured["schema"]["required"], ["scenes", "knowledge", "entity_mapping_proposals"])
        scene_schema = captured["schema"]["properties"]["scenes"]["items"]["properties"]
        self.assertNotIn("shots", scene_schema)

    def test_regular_user_global_list_contains_only_owned_runs(self) -> None:
        project = SimpleNamespace(project_id="project-1", name="Drama")
        workspace = {
            "agent_runs": [
                {"run_id": "own", "created_by": "user-1", "created_at": "2026-01-03T00:00:00+00:00", "output": [{"content": "private"}]},
                {"run_id": "other", "created_by": "user-2", "created_at": "2026-01-02T00:00:00+00:00"},
                {"run_id": "legacy", "created_at": "2026-01-01T00:00:00+00:00"},
            ]
        }
        with (
            patch("backend.app.services.project_agent_service.project_service.list_for_user", return_value=[project]),
            patch("backend.app.services.project_agent_service.workspace_service.load", return_value=workspace),
        ):
            runs = self.service.list_runs_for_user("user-1", False)

        self.assertEqual([run["run_id"] for run in runs], ["own"])
        self.assertNotIn("output", runs[0])
        self.assertEqual(runs[0]["output_count"], 1)

    def test_admin_global_list_contains_creator_for_all_runs(self) -> None:
        project = SimpleNamespace(project_id="project-1", name="Drama")
        workspace = {"agent_runs": [{"run_id": "other", "created_by": "user-2", "created_at": "2026-01-02T00:00:00+00:00"}]}
        creator = SimpleNamespace(user_id="user-2", email="creator@example.com", username="creator", nickname="Creator")
        with (
            patch("backend.app.services.project_agent_service.project_service.list_for_user", return_value=[project]),
            patch("backend.app.services.project_agent_service.workspace_service.load", return_value=workspace),
            patch("backend.app.services.project_agent_service.user_service.get_by_id", return_value=creator),
        ):
            runs = self.service.list_runs_for_user("admin-1", True)

        self.assertEqual(runs[0]["creator"]["user_id"], "user-2")
        self.assertEqual(runs[0]["creator"]["nickname"], "Creator")

    def test_run_detail_rejects_another_users_conversation(self) -> None:
        project = SimpleNamespace(project_id="project-1", name="Drama", members={"user-1": object(), "user-2": object()})
        run = {"run_id": "run-1", "created_by": "user-2"}
        with (
            patch("backend.app.services.project_agent_service.project_service.get_project", return_value=project),
            patch.object(self.service, "get_run", return_value=run),
        ):
            self.assertIsNone(self.service.get_run_for_user("project-1", "run-1", "user-1", False))
            self.assertEqual(self.service.get_run_for_user("project-1", "run-1", "user-2", False)["run_id"], "run-1")


if __name__ == "__main__":
    unittest.main()
