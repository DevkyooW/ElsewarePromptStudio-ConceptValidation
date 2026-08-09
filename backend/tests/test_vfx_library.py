import json
import tempfile
import unittest
from pathlib import Path

from backend.app.services.vfx_library_service import VFXLibraryService

REPO_ROOT = Path(__file__).resolve().parents[2]


class VFXLibraryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "vfx-library"
        self.catalog_path = Path(self.temporary.name) / "catalog.json"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write_catalog(self, entries: list[dict]) -> None:
        self.catalog_path.write_text(
            json.dumps(
                {
                    "version": "test",
                    "reference_boundary": "boundary rules",
                    "categories": [{"id": "core", "label": "Core effect forms"}],
                    "entries": entries,
                }
            ),
            encoding="utf-8",
        )

    def _make_asset(self, relative: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        return path

    def test_catalog_verifies_present_assets_and_drops_missing(self) -> None:
        self._make_asset("assets/core/present.png")
        self._write_catalog(
            [
                {"category": "core", "asset": "assets/core/present.png", "fx_family": "{FX:energy-burst}", "reusable": "bright core", "exclude": "HUD"},
                {"category": "core", "asset": "assets/core/missing.png", "fx_family": "{FX:water-pressure}", "reusable": "front", "exclude": "rulers"},
            ]
        )
        service = VFXLibraryService(self.root, self.catalog_path)
        snapshot = service.catalog()

        self.assertTrue(snapshot["available"])
        self.assertEqual(snapshot["total"], 1)
        entry = snapshot["entries"][0]
        self.assertEqual(entry["asset"], "assets/core/present.png")
        self.assertEqual(entry["fx_family"], "{FX:energy-burst}")
        self.assertEqual(entry["url"], "/api/vfx-library/asset?path=assets/core/present.png")
        self.assertGreater(entry["size_bytes"], 0)
        self.assertNotIn("assets/core/missing.png", [item["asset"] for item in snapshot["entries"]])

    def test_catalog_unavailable_when_root_absent(self) -> None:
        self._write_catalog([{"category": "core", "asset": "assets/core/x.png", "fx_family": "", "reusable": "r", "exclude": ""}])
        service = VFXLibraryService(self.root / "does-not-exist", self.catalog_path)
        snapshot = service.catalog()
        self.assertFalse(snapshot["available"])
        self.assertEqual(snapshot["entries"], [])
        self.assertEqual(snapshot["total"], 0)

    def test_catalog_unavailable_when_catalog_missing(self) -> None:
        service = VFXLibraryService(self.root, self.catalog_path)
        snapshot = service.catalog()
        self.assertFalse(snapshot["available"])
        self.assertEqual(snapshot["entries"], [])

    def test_prompt_context_reflects_availability(self) -> None:
        service = VFXLibraryService(self.root, self.catalog_path)
        self.assertEqual(service.prompt_context(), "")

        self._make_asset("assets/core/present.png")
        self._write_catalog([{"category": "core", "asset": "assets/core/present.png", "fx_family": "{FX:energy-burst}", "reusable": "bright core", "exclude": "HUD"}])
        context = service.prompt_context()
        self.assertIn("VFX REFERENCE LIBRARY", context)
        self.assertIn("assets/core/present.png", context)
        self.assertIn("{FX:energy-burst}", context)
        self.assertIn("bright core", context)

    def test_asset_file_rejects_traversal_and_absolute_paths(self) -> None:
        self._make_asset("assets/core/present.png")
        self._write_catalog([{"category": "core", "asset": "assets/core/present.png", "fx_family": "", "reusable": "r", "exclude": ""}])
        service = VFXLibraryService(self.root, self.catalog_path)

        self.assertIsNone(service.asset_file("../catalog.json"))
        self.assertIsNone(service.asset_file("..\\catalog.json"))
        self.assertIsNone(service.asset_file(str(self.catalog_path)))
        self.assertIsNone(service.asset_file("assets/core/absent.png"))
        resolved = service.asset_file("assets/core/present.png")
        self.assertIsNotNone(resolved)
        self.assertTrue(resolved.is_file())


@unittest.skipUnless(
    (REPO_ROOT / "data" / "vfx-library" / "assets").is_dir()
    and (REPO_ROOT / "skills" / "vfx-design" / "references" / "vfx-library" / "catalog.json").is_file(),
    "shipped VFX library assets not present (optional library)",
)
class ShippedVFXLibraryTests(unittest.TestCase):
    def test_shipped_catalog_fully_verifies_against_data_library(self) -> None:
        service = VFXLibraryService(
            REPO_ROOT / "data" / "vfx-library",
            REPO_ROOT / "skills" / "vfx-design" / "references" / "vfx-library" / "catalog.json",
        )
        snapshot = service.catalog()
        definition = json.loads(
            (REPO_ROOT / "skills" / "vfx-design" / "references" / "vfx-library" / "catalog.json").read_text(encoding="utf-8")
        )
        self.assertTrue(snapshot["available"])
        self.assertEqual(snapshot["total"], len(definition["entries"]))
        self.assertEqual(snapshot["total"], 26)
        categories = {entry["category"] for entry in snapshot["entries"]}
        self.assertEqual(
            categories,
            {"core", "teleport", "atmosphere-motion", "scale-composition", "materialization"},
        )


if __name__ == "__main__":
    unittest.main()
