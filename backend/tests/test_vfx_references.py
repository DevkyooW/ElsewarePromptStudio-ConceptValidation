"""Project-level VFX reference entries: manual CRUD and agent-driven archive import."""

import io
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.services.agent_run_store import AgentRunStore
from backend.app.services.project_agent_service import project_agent_service
from backend.app.services.project_service import project_service
from backend.app.services.user_service import user_service
from backend.app.services.workspace_service import WorkspaceService, workspace_service

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


class VfxReferenceWorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.service = WorkspaceService(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write_image(self, name: str = "fx.png") -> Path:
        path = Path(self.temporary.name) / name
        path.write_bytes(PNG_BYTES)
        return path

    def _assets_dir(self, project_id: str) -> Path:
        return Path(self.temporary.name) / "projects" / project_id / "vfx-assets"

    def test_add_list_delete_reference(self) -> None:
        source = self._write_image()
        item = self.service.add_vfx_reference(
            "project-1", source, "fx.png", "image/png", "\u80fd\u91cf\u7206\u53d1", "\u4eae\u6838\u4e0e\u5f84\u5411\u6761\u7eb9"
        )
        self.assertEqual(item["source"], "manual")
        self.assertEqual(len(self.service.list_vfx_references("project-1")), 1)
        stored = list(self._assets_dir("project-1").glob(f"{item['reference_id']}.*"))
        self.assertEqual(len(stored), 1)
        self.assertTrue(self.service.delete_vfx_reference("project-1", item["reference_id"]))
        self.assertEqual(self.service.list_vfx_references("project-1"), [])
        self.assertEqual(list(self._assets_dir("project-1").glob("*")), [])

    def test_rejects_non_image(self) -> None:
        path = Path(self.temporary.name) / "notes.txt"
        path.write_text("hello")
        with self.assertRaises(ValueError):
            self.service.add_vfx_reference("project-1", path, "notes.txt", "text/plain", "x", "y")

    def test_apply_vfx_import_skips_unsafe_and_missing_files(self) -> None:
        run_dir = self.service.vfx_import_dir("project-1", "agent_test")
        (run_dir / "assets").mkdir(parents=True)
        (run_dir / "assets" / "a.png").write_bytes(PNG_BYTES)
        (run_dir / "assets" / "b.jpg").write_bytes(b"\xff\xd8\xff")
        result = {
            "entries": [
                {"file": "assets/a.png", "name": "A", "description": "da", "fx_family": "{FX:a}", "category": "core", "exclude": ""},
                {"file": "assets/b.jpg", "name": "B", "description": "db", "fx_family": "", "category": "teleport", "exclude": "x"},
                {"file": "../evil.png", "name": "bad", "description": "", "fx_family": "", "category": "", "exclude": ""},
                {"file": "assets/missing.png", "name": "gone", "description": "", "fx_family": "", "category": "", "exclude": ""},
            ]
        }
        workspace = self.service.apply_vfx_import("project-1", result, source_run_id="agent_test")
        names = sorted(item["name"] for item in workspace["vfx_references"])
        self.assertEqual(names, ["A", "B"])
        self.assertTrue(all(item["source"] == "import" for item in workspace["vfx_references"]))
        self.assertFalse(run_dir.exists())
        with self.assertRaises(ValueError):
            self.service.apply_vfx_import("project-1", result, source_run_id="agent_test")

    def test_context_block_lists_references(self) -> None:
        source = self._write_image()
        self.service.add_vfx_reference(
            "project-1", source, "fx.png", "image/png", "A", "desc", fx_family="{FX:a}", category="core", exclude="ui"
        )
        context = self.service.vfx_reference_context("project-1")
        self.assertIn("PROJECT VFX REFERENCES", context)
        self.assertIn("{FX:a}", context)
        self.assertIn("exclude: ui", context)


class VfxReferenceHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        data_dir = self.temporary.name
        settings.DATA_DIR = data_dir
        user_service.__init__(data_dir)
        project_service.__init__(data_dir)
        workspace_service.__init__(data_dir)
        import backend.app.services.project_agent_service as pas_module

        self._store_patch = patch.object(pas_module, "agent_run_store", AgentRunStore(data_dir))
        self._store_patch.start()
        self.client = TestClient(app, base_url="http://localhost")
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self._store_patch.stop()
        self.temporary.cleanup()

    def _bootstrap(self) -> tuple:
        response = self.client.post(
            "/api/auth/register", json={"email": "vfx@test.local", "password": "SuperSecret123", "name": "Tester"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        response = self.client.post("/api/projects/", json={"name": "VFX", "project_type": "vertical_drama"}, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["project"]["project_id"], headers

    def test_manual_create_list_delete_flow(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.post(
            f"/api/projects/{project_id}/vfx-references",
            files={"file": ("burst.png", PNG_BYTES, "image/png")},
            data={"name": "Energy burst", "description": "bright core", "fx_family": "{FX:energy-burst}", "category": "core"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        reference = response.json()["reference"]
        self.assertEqual(reference["name"], "Energy burst")

        response = self.client.get(f"/api/projects/{project_id}/vfx-references", headers=headers)
        self.assertEqual(len(response.json()["references"]), 1)

        response = self.client.get(f"/api/projects/{project_id}/vfx-references/{reference['reference_id']}/file", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, PNG_BYTES)

        response = self.client.delete(f"/api/projects/{project_id}/vfx-references/{reference['reference_id']}", headers=headers)
        self.assertEqual(response.status_code, 200)
        response = self.client.get(f"/api/projects/{project_id}/vfx-references", headers=headers)
        self.assertEqual(response.json()["references"], [])

    def test_rejects_non_image_upload(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.post(
            f"/api/projects/{project_id}/vfx-references",
            files={"file": ("notes.txt", b"hello", "text/plain")},
            data={"name": "x", "description": "y"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_zip_import_agent_flow_and_apply(self) -> None:
        project_id, headers = self._bootstrap()
        archive = _make_zip(
            {
                "vfx-library/README.md": "# Catalog\n| assets/a.png | {FX:a} | glow | ui |",
                "vfx-library/assets/a.png": PNG_BYTES,
                "vfx-library/assets/b.jpg": b"\xff\xd8\xff",
            }
        )
        canned = {
            "skill_id": "vfx-import",
            "result": {
                "entries": [
                    {"file": "vfx-library/assets/a.png", "name": "A", "description": "glow", "fx_family": "{FX:a}", "category": "core", "exclude": "ui"},
                    {"file": "vfx-library/assets/b.jpg", "name": "B", "description": "inferred", "fx_family": "", "category": "uncategorized", "exclude": ""},
                ]
            },
        }
        with patch.object(project_agent_service, "_model_connection", return_value={
            "id": "test", "protocol": "openai", "base_url": "http://provider.test/v1", "api_key": "k", "model": "m"
        }), patch.object(project_agent_service, "run_vfx_import", new=AsyncMock(return_value=canned)):
            response = self.client.post(
                f"/api/projects/{project_id}/vfx-references/import",
                files={"file": ("kb.zip", archive, "application/zip")},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            run = response.json()["run"]
            self.assertEqual(run["run_type"], "vfx_import")

            deadline = time.time() + 10
            while time.time() < deadline:
                response = self.client.get(f"/api/projects/{project_id}/agents/runs/{run['run_id']}", headers=headers)
                run = response.json()["run"]
                if run["status"] != "running":
                    break
                time.sleep(0.05)
            self.assertEqual(run["status"], "completed", run.get("error"))

            response = self.client.post(f"/api/projects/{project_id}/agents/runs/{run['run_id']}/apply", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)

        response = self.client.get(f"/api/projects/{project_id}/vfx-references", headers=headers)
        names = sorted(item["name"] for item in response.json()["references"])
        self.assertEqual(names, ["A", "B"])

    def test_zip_import_requires_zip(self) -> None:
        project_id, headers = self._bootstrap()
        response = self.client.post(
            f"/api/projects/{project_id}/vfx-references/import",
            files={"file": ("kb.tar", b"nope", "application/octet-stream")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
