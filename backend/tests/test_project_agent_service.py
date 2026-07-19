import json
import os
import unittest
from unittest.mock import patch

import httpx

from backend.app.services.project_agent_service import AgentProviderError, ProjectAgentService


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
        self.assertEqual(captured["schema"]["required"], ["scenes", "knowledge"])


if __name__ == "__main__":
    unittest.main()
