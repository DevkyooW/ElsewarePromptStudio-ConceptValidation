import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.services.agent_run_store import AgentRunStore
from backend.app.services.project_contract_service import ProjectContractService
from backend.app.services.skill_runtime_service import SkillRuntimeService
from backend.app.services.workspace_service import WorkspaceService


class SourceRevisionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.service = WorkspaceService(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_script_saves_create_immutable_revisions_and_variant_mentions(self) -> None:
        first = "场景1 家中 夜\n阿明：别动\n\n场景2 老宅客厅 深夜\n阿明：我回来了"
        second = first + "\n旁白：门外开始下雨。"

        self.service.update_script("project-1", "第一稿", first)
        workspace = self.service.update_script("project-1", "第二稿", second)

        self.assertEqual(len(workspace["script_revisions"]), 2)
        self.assertEqual(workspace["script_revisions"][0]["content"].strip(), first)
        self.assertTrue(all(item["immutable"] for item in workspace["script_revisions"]))
        self.assertEqual(workspace["script"]["revision_id"], workspace["active_script_revision_id"])
        exact = {(item["kind"], item["exact_text"]) for item in workspace["source_registry"]["strict_anchors"]}
        self.assertIn(("character_name", "阿明"), exact)
        self.assertIn(("dialogue", "别动"), exact)
        self.assertIn(("dialogue", "我回来了"), exact)
        self.assertTrue(all(item["entity_id"] is None for item in workspace["source_registry"]["scene_mentions"]))
        self.assertEqual(workspace["source_registry"]["special_term_mentions"], [])

    def test_saving_identical_source_reuses_revision(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 房间\n甲：你好")
        workspace = self.service.update_script("project-1", "剧本", "场景1 房间\n甲：你好")
        self.assertEqual(len(workspace["script_revisions"]), 1)


class SkillRuntimeTests(unittest.TestCase):
    def test_manifest_version_stage_and_digest_are_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "demo"
            package.mkdir()
            (package / "SKILL.md").write_text("# Demo\nDo the work.", encoding="utf-8")
            (package / "manifest.yaml").write_text(
                "id: demo\ntitle: Demo Skill\nversion: 2.1.0\nstages: [script_breakdown]\nreferences: []\n",
                encoding="utf-8",
            )
            skill = SkillRuntimeService(directory).load("demo", stage="script_breakdown")

        self.assertEqual(skill.version, "2.1.0")
        self.assertEqual(skill.title, "Demo Skill")
        self.assertEqual(len(skill.digest), 64)


class AgentRunStoreTests(unittest.TestCase):
    def test_stream_output_is_stored_outside_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AgentRunStore(directory)
            store.save("project-1", {"run_id": "agent_1", "status": "running", "output": []})
            store.update("project-1", "agent_1", lambda run: run["output"].append({"content": "chunk"}))
            loaded = store.get("project-1", "agent_1")

        self.assertEqual(loaded["output"], [{"content": "chunk"}])


class ProjectContractTests(unittest.TestCase):
    def test_contract_locks_names_and_dialogue_but_preserves_scene_and_term_variants(self) -> None:
        project = SimpleNamespace(project_id="project-1", project_type="film", config={"working_language": "zh-CN", "production": {"aspect_ratio": "2.39:1"}})
        workspace = {"active_script_revision_id": "script_1"}
        with (
            patch("backend.app.services.project_contract_service.project_service.get_project", return_value=project),
            patch("backend.app.services.project_contract_service.workspace_service.load", return_value=workspace),
        ):
            contract = ProjectContractService().build("project-1")

        fidelity = contract["source_fidelity"]
        self.assertEqual(fidelity["exact_tokens"], ["character_name", "dialogue"])
        self.assertEqual(fidelity["variant_preserving_entities"], ["scene", "special_term"])
        self.assertEqual(contract["active_script_revision_id"], "script_1")


if __name__ == "__main__":
    unittest.main()
