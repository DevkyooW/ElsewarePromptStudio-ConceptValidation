"""End-to-end Agent task flow: UI-shaped submission, processing, return, apply, terminate.

Exercises the real HTTP stack (auth, project, workspace, agent endpoints) with the
model layer mocked, so the submit -> process -> return -> apply/terminate chain is
verified without a live provider.
"""

import asyncio
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.services.agent_run_store import AgentRunStore
from backend.app.services.project_agent_service import AgentProviderError, project_agent_service
from backend.app.services.project_service import ProjectService, project_service
from backend.app.services.user_service import UserService, user_service
from backend.app.services.workspace_service import WorkspaceService, workspace_service

FAKE_PROVIDER = {
    "id": "test-provider",
    "protocol": "openai",
    "base_url": "http://provider.test/v1",
    "api_key": "test-key",
    "model": "test-model",
}


def _shot_plan() -> dict:
    return {
        "shots": [
            {
                "source_scene_number": 1,
                "order": 1,
                "task": "建立",
                "shot_size": "wide",
                "camera_position": "high",
                "camera_movement": "static",
                "duration_seconds": 6,
                "description": "客厅全貌",
                "action_chain": "甲进门",
                "opening_state": "空镜",
                "continuity_carrier": "门",
                "dialogue_covered": [],
                "vfx_markers": [],
            },
            {
                "source_scene_number": 1,
                "order": 2,
                "task": "反应",
                "shot_size": "close-up",
                "camera_position": "eye",
                "camera_movement": "push in",
                "duration_seconds": 4,
                "description": "甲皱眉",
                "action_chain": "甲由笑转怒",
                "opening_state": "甲站立",
                "continuity_carrier": "茶杯",
                "dialogue_covered": ["先坐下"],
                "vfx_markers": [],
            },
        ],
        "batches": [{"source_scene_number": 1, "batch_index": 1, "shot_orders": [1, 2], "estimated_seconds": 10}],
    }


def _batch_prompts() -> dict:
    return {
        "batch_prompts": [
            {
                "source_scene_number": 1,
                "episode": 1,
                "batch_index": 1,
                "shot_orders": [1, 2],
                "estimated_seconds": 10,
                "content": "【基础设定】客厅…",
                "metadata": {
                    "shot_count": 2,
                    "dialogue_summary": "先坐下",
                    "characters": "甲",
                    "emotional_direction": "压抑",
                    "scene": "客厅",
                },
            }
        ]
    }


class AgentTaskFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        data_dir = self.temporary.name
        settings.DATA_DIR = data_dir
        # Re-home every file-backed singleton on the temp dir so tests never
        # touch the real data/ tree.
        user_service.__init__(data_dir)
        project_service.__init__(data_dir)
        workspace_service.__init__(data_dir)
        import backend.app.services.project_agent_service as pas_module

        self._store_patch = patch.object(pas_module, "agent_run_store", AgentRunStore(data_dir))
        self._store_patch.start()
        # base_url keeps the Host header inside the configured trusted hosts.
        # Context-managed client keeps one portal alive across requests so the
        # endpoint background tasks can run and finish between calls.
        self.client = TestClient(app, base_url="http://localhost")
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self._store_patch.stop()
        self.temporary.cleanup()

    def _register(self, email: str) -> dict:
        response = self.client.post(
            "/api/auth/register", json={"email": email, "password": "SuperSecret123", "name": "Tester"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _bootstrap_project(self, email: str) -> tuple[str, dict]:
        body = self._register(email)
        headers = self._auth(body["access_token"])
        response = self.client.post("/api/projects/", json={"name": "任务链路", "project_type": "vertical_drama"}, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        project_id = response.json()["project"]["project_id"]
        response = self.client.put(
            f"/api/projects/{project_id}/script",
            json={"title": "第一稿", "content": "场景1 客厅 夜\n甲：先坐下"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        response = self.client.post(f"/api/projects/{project_id}/script/analyze", json={"use_ai": False}, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        return project_id, headers

    def _poll_run(self, project_id: str, run_id: str, headers: dict, timeout: float = 10.0) -> dict:
        deadline = time.time() + timeout
        run: dict = {}
        while time.time() < deadline:
            response = self.client.get(f"/api/projects/{project_id}/agents/runs/{run_id}", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            if run["status"] != "running":
                return run
            time.sleep(0.05)
        raise AssertionError(f"Agent run {run_id} still running after {timeout}s: {run.get('error')}")

    def test_submit_returns_503_when_model_connection_missing(self) -> None:
        project_id, headers = self._bootstrap_project("noprovider@test.local")
        broken = {**FAKE_PROVIDER, "base_url": "", "model": ""}
        with patch.object(project_agent_service, "_model_connection", return_value=broken):
            response = self.client.post(f"/api/projects/{project_id}/agents/shot-design", json={"scene_ids": []}, headers=headers)
        self.assertEqual(response.status_code, 503)

    def test_shot_design_submit_process_apply_chain(self) -> None:
        project_id, headers = self._bootstrap_project("shotdesign@test.local")
        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service,
            "run_shot_design",
            new=AsyncMock(return_value={"skill_id": "shot-design", "result": _shot_plan()}),
        ):
            response = self.client.post(f"/api/projects/{project_id}/agents/shot-design", json={"scene_ids": []}, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            self.assertEqual(run["status"], "running")
            self.assertEqual(run["run_type"], "shot_design")
            self.assertEqual(run["skill_id"], "shot-design")
            self.assertEqual(run["engine"], project_agent_service.selected_engine())

        run = self._poll_run(project_id, run["run_id"], headers)
        self.assertEqual(run["status"], "completed", run.get("error"))
        self.assertEqual(run["progress"], 100)
        self.assertEqual(len(run["result"]["shots"]), 2)
        self.assertEqual(len(run["result"]["batches"]), 1)

        response = self.client.post(f"/api/projects/{project_id}/agents/runs/{run['run_id']}/apply", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "applied")
        self.assertTrue(body["run"].get("applied_at"))
        scene = next(item for item in body["workspace"]["scenes"] if item["scene_number"] == 1)
        self.assertEqual(len(scene["shots"]), 2)
        self.assertEqual(scene["shots"][0]["task"], "建立")
        self.assertEqual(scene["batches"][0]["shot_orders"], [1, 2])

        response = self.client.get("/api/agent-runs", headers=headers)
        self.assertEqual(response.status_code, 200)
        listed = next(item for item in response.json()["runs"] if item["run_id"] == run["run_id"])
        self.assertEqual(listed["plan"], {"run_type": "shot_design", "shots": 2, "batches": 1, "scenes": 1})
        self.assertEqual(listed["project_name"], "任务链路")
        self.assertNotIn("result", listed)

    def test_prompt_generation_submit_and_apply(self) -> None:
        project_id, headers = self._bootstrap_project("promptgen@test.local")
        workspace_service.apply_shot_design(project_id, _shot_plan())
        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service,
            "run_prompt_generation",
            new=AsyncMock(return_value={"skill_id": "prompt-generation", "result": _batch_prompts()}),
        ):
            response = self.client.post(
                f"/api/projects/{project_id}/agents/prompt-generation", json={"scene_ids": []}, headers=headers
            )
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            self.assertEqual(run["run_type"], "prompt_generation")

        run = self._poll_run(project_id, run["run_id"], headers)
        self.assertEqual(run["status"], "completed", run.get("error"))

        response = self.client.post(f"/api/projects/{project_id}/agents/runs/{run['run_id']}/apply", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        workspace = response.json()["workspace"]
        self.assertEqual(len(workspace["generated_prompts"]), 1)
        self.assertEqual(workspace["generated_prompts"][0]["batch_index"], 1)
        self.assertEqual(workspace["generated_prompts"][0]["model_used"], "test-model")

    def test_scene_analysis_submit_and_apply(self) -> None:
        project_id, headers = self._bootstrap_project("sceneanalysis@test.local")
        canned = {
            "scenes": [
                {
                    "source_scene_number": 1,
                    "title": "场景1 客厅 夜",
                    "resolved_scene_title": "场景1 客厅 夜",
                    "continuation_of_source_scene_number": None,
                    "summary": "甲请乙坐下",
                    "narrative_goal": "开场",
                    "conflict": "无",
                    "emotional_shift": "平静",
                    "continuity_notes": "",
                    "characters": ["甲"],
                    "props": [],
                    "special_terms": [],
                }
            ],
            "knowledge": [],
            "entity_mapping_proposals": [],
        }
        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service,
            "run_script_analysis",
            new=AsyncMock(return_value={"skill_id": "script-analysis", "result": canned}),
        ):
            response = self.client.post(
                f"/api/projects/{project_id}/agents/scene-analysis",
                json={"scene_numbers": [], "prompt": "", "manual_conversation": False},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            self.assertEqual(run["run_type"], "scene_analysis")

        run = self._poll_run(project_id, run["run_id"], headers)
        self.assertEqual(run["status"], "completed", run.get("error"))

        response = self.client.post(f"/api/projects/{project_id}/agents/runs/{run['run_id']}/apply", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        workspace = response.json()["workspace"]
        self.assertEqual(len(workspace["scenes"]), 1)
        self.assertEqual(workspace["scenes"][0]["summary"], "甲请乙坐下")

    def test_provider_failure_is_recorded_not_crashed(self) -> None:
        project_id, headers = self._bootstrap_project("failure@test.local")

        async def boom(self_service, *args, **kwargs):
            raise AgentProviderError("provider exploded")

        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service.__class__, "run_shot_design", boom
        ):
            response = self.client.post(f"/api/projects/{project_id}/agents/shot-design", json={"scene_ids": []}, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]

        run = self._poll_run(project_id, run["run_id"], headers)
        self.assertEqual(run["status"], "failed")
        self.assertIn("provider exploded", run["error"])

        response = self.client.post(f"/api/projects/{project_id}/agents/runs/{run['run_id']}/apply", headers=headers)
        self.assertEqual(response.status_code, 409)

    def test_cancel_running_task(self) -> None:
        project_id, headers = self._bootstrap_project("cancel@test.local")

        async def slow(self_service, *args, **kwargs):
            await asyncio.sleep(5)
            return {"skill_id": "shot-design", "provider_id": "x", "engine": "x", "model": "x", "result": _shot_plan()}

        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service.__class__, "run_shot_design", slow
        ):
            response = self.client.post(f"/api/projects/{project_id}/agents/shot-design", json={"scene_ids": []}, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            self.assertEqual(run["status"], "running")

            response = self.client.post(f"/api/agent-runs/{project_id}/{run['run_id']}/cancel", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            cancelled = response.json()["run"]
            self.assertEqual(cancelled["status"], "cancelled")
            self.assertEqual(cancelled["progress"], 100)
            self.assertTrue(cancelled.get("finished_at"))

        run = self._poll_run(project_id, run["run_id"], headers)
        self.assertEqual(run["status"], "cancelled")

    def test_delete_run_removes_it_from_listings(self) -> None:
        project_id, headers = self._bootstrap_project("delete@test.local")
        with patch.object(project_agent_service, "_model_connection", return_value=FAKE_PROVIDER), patch.object(
            project_agent_service,
            "run_shot_design",
            new=AsyncMock(return_value={"skill_id": "shot-design", "result": _shot_plan()}),
        ):
            response = self.client.post(f"/api/projects/{project_id}/agents/shot-design", json={"scene_ids": []}, headers=headers)
            run = response.json()["run"]

        run = self._poll_run(project_id, run["run_id"], headers)
        response = self.client.delete(f"/api/agent-runs/{project_id}/{run['run_id']}", headers=headers)
        self.assertEqual(response.status_code, 200)

        response = self.client.get(f"/api/projects/{project_id}/agents/runs/{run['run_id']}", headers=headers)
        self.assertEqual(response.status_code, 404)
        response = self.client.get("/api/agent-runs", headers=headers)
        self.assertNotIn(run["run_id"], [item["run_id"] for item in response.json()["runs"]])


if __name__ == "__main__":
    unittest.main()
