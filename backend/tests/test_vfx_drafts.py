"""VFX image-generation drafts: service behavior and HTTP endpoints."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.services.agent_run_store import AgentRunStore
from backend.app.services.imagegen_service import ImageGenResult, imagegen_service
from backend.app.services.project_service import project_service
from backend.app.services.user_service import user_service
from backend.app.services.vfx_draft_service import VfxDraftError, VfxDraftService
from backend.app.services.workspace_service import WorkspaceService, workspace_service

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class VfxDraftServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        data_dir = self.temporary.name
        self.workspace = WorkspaceService(data_dir)
        self.service = VfxDraftService(data_dir, workspace=self.workspace, imagegen=imagegen_service)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _add_reference(self, project_id: str) -> dict:
        source = Path(self.temporary.name) / "fx.png"
        source.write_bytes(PNG_BYTES)
        return self.workspace.add_vfx_reference(
            project_id, source, "fx.png", "image/png", "Burst", "bright", source="manual"
        )

    def test_create_requires_prompt(self) -> None:
        with self.assertRaises(VfxDraftError):
            self.service.create_draft("p1", "u1", prompt="   ")

    def test_create_filters_unknown_reference_ids(self) -> None:
        project_id = "p1"
        reference = self._add_reference(project_id)
        draft = self.service.create_draft(
            project_id, "u1", prompt="glow", reference_ids=[reference["reference_id"], "nope"]
        )
        self.assertEqual(draft["reference_ids"], [reference["reference_id"]])
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["auto_generate"], True)

    def test_update_and_delete(self) -> None:
        draft = self.service.create_draft("p1", "u1", prompt="glow")
        updated = self.service.update_draft(
            "p1", draft["draft_id"], title="Hero FX", auto_generate=False, images_per_request=2
        )
        self.assertEqual(updated["title"], "Hero FX")
        self.assertFalse(updated["auto_generate"])
        self.assertEqual(updated["images_per_request"], 2)
        self.assertTrue(self.service.delete_draft("p1", draft["draft_id"]))
        self.assertIsNone(self.service.get_draft("p1", draft["draft_id"]))

    def test_confirm_image_imports_reference(self) -> None:
        draft = self.service.create_draft("p1", "u1", prompt="glow")
        image_dir = self.service._images_dir("p1", draft["draft_id"])
        image_dir.mkdir(parents=True, exist_ok=True)
        image_id = "img-1"
        (image_dir / f"{image_id}.png").write_bytes(PNG_BYTES)
        drafts = self.service._load("p1")
        drafts[0]["images"].append({"image_id": image_id, "media_type": "image/png", "size_bytes": len(PNG_BYTES), "confirmed": False, "reference_id": None, "created_at": "now"})
        self.service._save("p1", drafts)
        draft, reference = self.service.confirm_image(
            "p1", draft["draft_id"], image_id, name="Confirmed FX", description="kept"
        )
        self.assertTrue(draft["images"][0]["confirmed"])
        self.assertEqual(reference["source"], "imagegen-draft")
        references = self.workspace.list_vfx_references("p1")
        self.assertEqual(len(references), 1)
        with self.assertRaises(VfxDraftError):
            self.service.confirm_image("p1", draft["draft_id"], image_id, name="Again")

    def test_recover_interrupted_marks_failed(self) -> None:
        draft = self.service.create_draft("p1", "u1", prompt="glow")
        drafts = self.service._load("p1")
        drafts[0]["status"] = "generating"
        self.service._save("p1", drafts)
        self.assertEqual(self.service.recover_interrupted(), 1)
        self.assertEqual(self.service.get_draft("p1", draft["draft_id"])["status"], "failed")


class VfxDraftHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        data_dir = self.temporary.name
        settings.DATA_DIR = data_dir
        user_service.__init__(data_dir)
        project_service.__init__(data_dir)
        workspace_service.__init__(data_dir)
        import backend.app.services.project_agent_service as pas_module
        import backend.app.services.vfx_draft_service as vds_module

        self._store_patch = patch.object(pas_module, "agent_run_store", AgentRunStore(data_dir))
        self._store_patch.start()
        self._draft_service_patch = patch.object(
            vds_module, "vfx_draft_service", VfxDraftService(data_dir)
        )
        self._draft_service_patch.start()
        import backend.app.api.vfx_drafts as vfx_drafts_api

        self._api_service_patch = patch.object(
            vfx_drafts_api, "vfx_draft_service", vds_module.vfx_draft_service
        )
        self._api_service_patch.start()
        self.client = TestClient(app, base_url="http://localhost")
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self._api_service_patch.stop()
        self._draft_service_patch.stop()
        self._store_patch.stop()
        self.temporary.cleanup()

    def _bootstrap(self) -> tuple:
        response = self.client.post(
            "/api/auth/register", json={"email": "draft@test.local", "password": "SuperSecret123", "name": "Tester"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        response = self.client.post(
            "/api/projects/", json={"name": "Drafts", "project_type": "vertical_drama"}, headers=headers
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["project"]["project_id"], headers

    def test_status_reports_unconfigured_by_default(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.get(f"/api/projects/{project_id}/vfx-drafts/status", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertFalse(body["configured"])
        self.assertNotIn("api_key", body)

    def test_draft_lifecycle_with_mocked_generation(self) -> None:
        project_id, headers = self._bootstrap()
        connection = {"endpoint": "http://mock", "api_key": "", "model": "mock", "size": "512x512", "images_per_request": 1, "timeout_seconds": 5, "use_edit_endpoint_with_references": True, "source": "default"}
        results = [ImageGenResult(data=PNG_BYTES, media_type="image/png")]
        with patch.object(imagegen_service, "resolve_connection", return_value=connection), patch.object(
            imagegen_service, "generate", new=AsyncMock(return_value=results)
        ):
            response = self.client.post(
                f"/api/projects/{project_id}/vfx-drafts",
                json={"prompt": "electric burst", "auto_generate": True},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            draft = response.json()["draft"]
            self.assertEqual(draft["status"], "generating")
            for _ in range(20):
                response = self.client.get(
                    f"/api/projects/{project_id}/vfx-drafts/{draft['draft_id']}", headers=headers
                )
                draft = response.json()["draft"]
                if draft["status"] != "generating":
                    break
            self.assertEqual(draft["status"], "completed", draft.get("error"))
            image = draft["images"][0]

            response = self.client.get(
                f"/api/projects/{project_id}/vfx-drafts/{draft['draft_id']}/images/{image['image_id']}/file",
                headers=headers,
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, PNG_BYTES)

            response = self.client.post(
                f"/api/projects/{project_id}/vfx-drafts/{draft['draft_id']}/images/{image['image_id']}/confirm",
                json={"name": "Hero burst", "description": "final"},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["reference"]["name"], "Hero burst")

        response = self.client.get(f"/api/projects/{project_id}/vfx-references", headers=headers)
        self.assertEqual(len(response.json()["references"]), 1)

        response = self.client.delete(
            f"/api/projects/{project_id}/vfx-drafts/{draft['draft_id']}", headers=headers
        )
        self.assertEqual(response.status_code, 200)

    def test_create_without_auto_generate_stays_idle(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.post(
            f"/api/projects/{project_id}/vfx-drafts",
            json={"prompt": "smoke", "auto_generate": False},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        draft = response.json()["draft"]
        self.assertEqual(draft["status"], "draft")
        response = self.client.patch(
            f"/api/projects/{project_id}/vfx-drafts/{draft['draft_id']}",
            json={"title": "Smoke draft"},
            headers=headers,
        )
        self.assertEqual(response.json()["draft"]["title"], "Smoke draft")

    def test_generate_requires_configured_model(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.post(
            f"/api/projects/{project_id}/vfx-drafts",
            json={"prompt": "sparks", "auto_generate": True},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400, response.text)


class ImageGenPreferenceTests(unittest.TestCase):
    def test_sanitize_imagegen_fields(self) -> None:
        sanitized = user_service._sanitize_preferences(
            {
                "imagegen_mode": "custom",
                "imagegen_endpoint": " https://img.example.com/v1 ",
                "imagegen_api_key": " key123 ",
                "imagegen_model": "nano-banana",
            }
        )
        self.assertEqual(sanitized["imagegen_mode"], "custom")
        self.assertEqual(sanitized["imagegen_endpoint"], "https://img.example.com/v1")
        self.assertEqual(sanitized["imagegen_api_key"], "key123")
        self.assertEqual(sanitized["imagegen_model"], "nano-banana")

    def test_invalid_mode_falls_back_to_default(self) -> None:
        sanitized = user_service._sanitize_preferences({"imagegen_mode": "bogus"})
        self.assertEqual(sanitized["imagegen_mode"], "default")


if __name__ == "__main__":
    unittest.main()