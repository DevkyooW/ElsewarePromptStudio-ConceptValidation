import tempfile
import unittest
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.services.agent_run_store import AgentRunStore
from backend.app.services.project_contract_service import ProjectContractService
from backend.app.services.skill_runtime_service import SkillRuntimeService
from backend.app.services.workspace_service import BreakdownConfirmationRequired, WorkspaceService
from backend.app.models.project import Project
from backend.app.models.user import UserAccount
from backend.app.services.project_service import ProjectService


class ProjectMemberIdentityTests(unittest.TestCase):
    def test_legacy_member_dictionary_key_is_replaced_by_immutable_user_uuid(self) -> None:
        account_uuid = "59c73763-9ee7-4456-87a3-1776e2677494"
        project = Project.from_dict({
            "project_id": "7dc090dc-52ae-4c4e-941f-14544193d653",
            "owner_id": "owner@example.com",
            "members": {
                "owner@example.com": {"user_id": account_uuid, "role": "owner", "capabilities": []},
            },
        })

        self.assertEqual(project.owner_id, account_uuid)
        self.assertEqual(list(project.members), [account_uuid])
        self.assertEqual(project.members[account_uuid].user_id, account_uuid)

    def test_legacy_email_membership_is_migrated_and_removed_by_uuid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = ProjectService(directory)
            account = UserAccount(user_id="59c73763-9ee7-4456-87a3-1776e2677494", email="member@example.com")
            service.index_file.parent.mkdir(parents=True)
            service.index_file.write_text(json.dumps({"project-1": {
                "project_id": "project-1", "owner_id": "owner-id", "members": {
                    "owner-id": {"user_id": "owner-id", "role": "owner"},
                    "member@example.com": {"user_id": "member@example.com", "role": "editor"},
                },
            }}), encoding="utf-8")
            with patch("backend.app.services.project_service.user_service.list_users", return_value=[account]):
                project = service.get_project("project-1")
                self.assertIn(account.user_id, project.members)
                removed = service.remove_member("project-1", account.user_id)

            self.assertNotIn(account.user_id, removed.members)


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
        self.service.create_script_draft("project-1")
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
        self.service.create_script_draft("project-1")
        workspace = self.service.update_script("project-1", "剧本", "场景1 房间\n甲：你好")
        self.assertEqual(len(workspace["script_revisions"]), 2)
        self.assertEqual(workspace["scenes"], [])

    def test_locked_script_requires_explicit_new_version_and_can_compare(self) -> None:
        self.service.update_script("project-1", "剧本", "第一场\n旧内容")
        with self.assertRaisesRegex(ValueError, "Create a new script version"):
            self.service.update_script("project-1", "剧本", "第一场\n新内容")
        draft_workspace = self.service.create_script_draft("project-1")
        self.assertEqual(draft_workspace["script_draft"]["revision_number"], 2)
        saved = self.service.update_script("project-1", "剧本", "第一场\n新内容")
        comparison = self.service.compare_script_revisions(
            "project-1", saved["script_revisions"][0]["revision_id"], saved["script_revisions"][1]["revision_id"]
        )
        self.assertTrue(comparison["changes"])
        self.assertIsNone(saved["script_draft"])

    def test_switching_script_revision_can_roll_back_downstream(self) -> None:
        first = self.service.update_script("project-1", "剧本", "场景1 客厅\n旧内容")
        first_id = first["active_script_revision_id"]
        self.service.analyze_script("project-1")
        self.service.create_script_draft("project-1")
        self.service.update_script("project-1", "剧本", "场景1 客厅\n新内容")
        workspace = self.service.activate_script_revision("project-1", first_id, rollback_downstream=True)
        self.assertEqual(workspace["active_script_revision_id"], first_id)
        self.assertEqual(workspace["scenes"], [])

    def test_long_repetitive_script_diff_uses_bounded_line_comparison(self) -> None:
        lines = [f"EP1 Sc{index}\n重复对白：保持不变\n" for index in range(1, 5001)]
        before = "".join(lines)
        lines[2499] = "EP1 Sc2500\n修改后的对白：现在离开\n"
        after = "".join(lines)

        changes = self.service._fast_script_diff(before, after)

        self.assertLessEqual(len(changes), 2)
        self.assertTrue(any("修改后的对白" in after[item["right_start"]:item["right_end"]] for item in changes))

    def test_changed_scene_can_be_ignored_and_aligned_to_active_version(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 客厅\n旧内容")
        workspace = self.service.analyze_script("project-1")
        scene_id = workspace["scenes"][0]["scene_id"]
        self.service.create_script_draft("project-1")
        workspace = self.service.update_script("project-1", "剧本", "场景1 客厅\n新内容")
        self.assertEqual(workspace["scenes"][0]["revision_alignment_status"], "needs_review")
        workspace = self.service.update_scene_analysis("project-1", scene_id, {"revision_alignment_status": "ignored"})
        self.assertEqual(workspace["scenes"][0]["script_revision_id"], workspace["active_script_revision_id"])
        self.assertFalse(workspace["scenes"][0]["script_change_affected"])

    def test_agent_script_edit_creates_draft_without_activating_by_default(self) -> None:
        original = self.service.update_script("project-1", "剧本", "场景1\n旧内容")
        active_id = original["active_script_revision_id"]
        workspace = self.service.apply_agent_script_draft("project-1", {
            "revised_title": "Agent 改稿", "revised_script": "场景1\n新内容", "change_summary": "更新内容",
        })
        self.assertEqual(workspace["active_script_revision_id"], active_id)
        self.assertEqual(workspace["script"]["content"].strip(), "场景1\n旧内容")
        self.assertEqual(workspace["script_draft"]["content"].strip(), "场景1\n新内容")

    def test_agent_script_edit_can_activate_only_when_explicitly_authorized(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1\n旧内容")
        workspace = self.service.apply_agent_script_draft("project-1", {
            "revised_title": "Agent 改稿", "revised_script": "场景1\n新内容",
        }, auto_activate=True)
        self.assertEqual(len(workspace["script_revisions"]), 2)
        self.assertIsNone(workspace["script_draft"])
        self.assertEqual(workspace["script"]["content"].strip(), "场景1\n新内容")

    def test_continuation_heading_preserves_source_title_and_resolves_previous_scene(self) -> None:
        script = "场景1 客厅 夜\n甲：先坐下\n\n场景2 接上文\n乙：我不坐"
        self.service.update_script("project-1", "剧本", script)
        workspace = self.service.analyze_script("project-1")
        first, second = workspace["scenes"]

        self.assertEqual(second["title"], "EP01 Sc02 · 场景2 接上文")
        self.assertEqual(second["source_title"], "场景2 接上文")
        self.assertEqual(second["resolved_title"], first["resolved_title"])
        self.assertEqual(second["location_resolution_status"], "resolved_from_previous")
        self.assertEqual(second["continuation_of_source_scene_number"], 1)
        self.assertEqual(second["shots"], [])

    def test_rule_breakdown_requires_confirmation_for_large_number_repairs(self) -> None:
        script = "场景9 甲\n内容A\n场景9 乙\n内容B\n场景9 丙\n内容C\n场景9 丁\n内容D"
        self.service.update_script("project-1", "剧本", script)
        with self.assertRaises(BreakdownConfirmationRequired):
            self.service.analyze_script("project-1")
        workspace = self.service.analyze_script("project-1", confirm_large_repairs=True)
        self.assertEqual([scene["display_label"] for scene in workspace["scenes"]], ["EP01 Sc01", "EP01 Sc02", "EP01 Sc03", "EP01 Sc04"])

    def test_semantic_breakdown_replaces_scenes_with_episode_scene_labels(self) -> None:
        script = "第一集\n场景1 客厅\n甲：你好"
        self.service.update_script("project-1", "剧本", script)
        result = {"scenes": [{"episode": 1, "scene_number": 1, "title": "客厅", "source_text": script, "summary": "甲打招呼"}]}
        workspace = self.service.apply_semantic_breakdown("project-1", result, source_run_id="agent_semantic", confirm_large_repairs=True)
        self.assertEqual(workspace["scenes"][0]["display_label"], "EP01 Sc01")
        self.assertEqual(workspace["scenes"][0]["summary"], "甲打招呼")

    def test_clear_summaries_preserves_other_scene_analysis(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 客厅\n甲：你好")
        workspace = self.service.analyze_script("project-1")
        scene = workspace["scenes"][0]
        self.service.update_scene_analysis("project-1", scene["scene_id"], {"summary": "问候", "conflict": "迟疑"})

        workspace = self.service.clear_scene_summaries("project-1")

        self.assertEqual(workspace["scenes"][0]["summary"], "")
        self.assertEqual(workspace["scenes"][0]["conflict"], "迟疑")

    def test_delete_all_scenes_preserves_script_and_removes_scene_records(self) -> None:
        script = "场景1 客厅\n甲：你好"
        self.service.update_script("project-1", "剧本", script)
        self.service.analyze_script("project-1")

        workspace = self.service.delete_all_scenes("project-1")

        self.assertEqual(workspace["scenes"], [])
        self.assertEqual(workspace["script"]["content"].strip(), script)
        self.assertEqual(workspace["source_registry"]["scene_mentions"], [])

    def test_single_scene_agent_result_merges_and_clear_keeps_source_scenes(self) -> None:
        script = "场景1 客厅 夜\n甲：先坐下\n\n场景2 接上文\n乙：我不坐"
        self.service.update_script("project-1", "剧本", script)
        self.service.analyze_script("project-1")
        result = {
            "scenes": [{
                "source_scene_number": 2,
                "title": "场景2 接上文",
                "resolved_scene_title": "不应覆盖本地解析",
                "continuation_of_source_scene_number": 1,
                "summary": "乙拒绝坐下。",
                "narrative_goal": "升级对立",
                "conflict": "服从与拒绝",
                "emotional_shift": "克制转强硬",
                "continuity_notes": "承接上一场",
                "characters": ["乙"],
                "props": [],
                "special_terms": [],
            }],
            "knowledge": [],
            "entity_mapping_proposals": [],
        }
        workspace = self.service.apply_ai_analysis("project-1", result, source_run_id="run-1")

        self.assertEqual(len(workspace["scenes"]), 2)
        self.assertEqual(workspace["scenes"][0]["summary"], "")
        self.assertEqual(workspace["scenes"][1]["summary"], "乙拒绝坐下。")
        self.assertEqual(workspace["scenes"][1]["resolved_title"], workspace["scenes"][0]["resolved_title"])
        cleared = self.service.clear_scene_analysis("project-1")
        self.assertEqual(len(cleared["scenes"]), 2)
        self.assertEqual(cleared["scenes"][1]["summary"], "")
        self.assertEqual(cleared["scenes"][1]["title"], "EP01 Sc02 · 场景2 接上文")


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


class ShotDesignApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.service = WorkspaceService(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_apply_shot_design_groups_shots_and_batches_per_scene(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 客厅 夜\n甲：先坐下\n\n场景2 卧室 夜\n乙：我不坐")
        self.service.analyze_script("project-1")
        result = {
            "shots": [
                {"source_scene_number": 1, "order": 2, "task": "反应", "shot_size": "close-up", "camera_position": "low", "camera_movement": "push in", "duration_seconds": 4, "description": "甲皱眉", "action_chain": "甲由笑转怒", "opening_state": "甲站立", "continuity_carrier": "茶杯", "dialogue_covered": ["先坐下"], "vfx_markers": []},
                {"source_scene_number": 1, "order": 1, "task": "建立", "shot_size": "wide", "camera_position": "high", "camera_movement": "static", "duration_seconds": 6, "description": "客厅全貌", "action_chain": "甲进门", "opening_state": "空镜", "continuity_carrier": "门", "dialogue_covered": [], "vfx_markers": ["{FX:rain}"]},
                {"source_scene_number": 2, "order": 1, "task": "建立", "shot_size": "medium", "camera_position": "eye", "camera_movement": "pan", "duration_seconds": 5, "description": "卧室", "action_chain": "乙转身", "opening_state": "乙背对", "continuity_carrier": "床", "dialogue_covered": ["我不坐"], "vfx_markers": []},
            ],
            "batches": [
                {"source_scene_number": 1, "batch_index": 1, "shot_orders": [1, 2], "estimated_seconds": 10},
                {"source_scene_number": 2, "batch_index": 1, "shot_orders": [1], "estimated_seconds": 5},
            ],
        }
        workspace = self.service.apply_shot_design("project-1", result, source_run_id="agent_x")
        scene1, scene2 = workspace["scenes"]

        self.assertEqual([shot["order"] for shot in scene1["shots"]], [1, 2])
        self.assertEqual(scene1["shots"][0]["camera"], "static")
        self.assertEqual(scene1["shots"][1]["camera"], "push in")
        self.assertEqual(scene1["shots"][0]["duration_seconds"], 6.0)
        self.assertEqual(scene1["shots"][1]["dialogue_covered"], ["先坐下"])
        self.assertTrue(all(shot["source_run_id"] == "agent_x" for shot in scene1["shots"]))
        self.assertEqual(scene1["batches"], [{"batch_index": 1, "shot_orders": [1, 2], "estimated_seconds": 10.0}])
        self.assertEqual(len(scene2["shots"]), 1)
        self.assertEqual(scene2["shots"][0]["vfx_markers"], [])

    def test_apply_shot_design_ignores_unknown_scene_numbers(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 客厅 夜\n甲：先坐下")
        self.service.analyze_script("project-1")
        workspace = self.service.apply_shot_design("project-1", {"shots": [{"source_scene_number": 9, "order": 1, "task": "x", "shot_size": "wide", "camera_position": "high", "camera_movement": "static", "duration_seconds": 5, "description": "d", "action_chain": "a", "opening_state": "o", "continuity_carrier": "c", "dialogue_covered": [], "vfx_markers": []}], "batches": []})
        self.assertEqual(workspace["scenes"][0]["shots"], [])

    def test_apply_batch_prompts_appends_prompts_with_scene_link(self) -> None:
        self.service.update_script("project-1", "剧本", "场景1 客厅 夜\n甲：先坐下")
        workspace = self.service.analyze_script("project-1")
        scene_id = workspace["scenes"][0]["scene_id"]
        result = {
            "batch_prompts": [
                {"source_scene_number": 1, "episode": 1, "batch_index": 1, "shot_orders": [1, 2], "estimated_seconds": 10, "content": "Base settings...\nStoryboard: 甲进门。", "metadata": {"shot_count": 2, "dialogue_summary": "先坐下", "characters": "甲", "emotional_direction": "克制", "scene": "客厅"}},
                {"source_scene_number": 1, "episode": 1, "batch_index": 2, "shot_orders": [3], "estimated_seconds": 5, "content": "   ", "metadata": {"shot_count": 1, "dialogue_summary": "", "characters": "甲", "emotional_direction": "平", "scene": "客厅"}},
            ]
        }
        workspace = self.service.apply_batch_prompts("project-1", result, source_run_id="agent_y", model="tier-2")
        prompts = workspace["generated_prompts"]

        self.assertEqual(len(prompts), 1)
        prompt = prompts[0]
        self.assertEqual(prompt["scene_id"], scene_id)
        self.assertIsNone(prompt["shot_id"])
        self.assertEqual(prompt["shot_orders"], [1, 2])
        self.assertEqual(prompt["batch_index"], 1)
        self.assertEqual(prompt["model_used"], "tier-2")
        self.assertEqual(prompt["source_run_id"], "agent_y")
        self.assertEqual(prompt["metadata"]["shot_count"], 2)
        self.assertEqual(prompt["generation_count"], 1)


if __name__ == "__main__":
    unittest.main()
