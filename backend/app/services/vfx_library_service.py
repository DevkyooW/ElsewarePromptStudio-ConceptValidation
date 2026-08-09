"""Optional VFX reference image library with conditional discovery.

The library is an independent, optional image knowledge base consumed by the
``vfx-design`` Skill and surfaced to ``shot-design`` / ``prompt-generation``.
The runtime verifies each catalog asset file before exposing it; when the
library directory or catalog is absent, an empty catalog is returned and
generation continues unblocked (library absence must never block generation).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_ROOT = Path("data") / "vfx-library"
_DEFAULT_CATALOG = Path("skills") / "vfx-design" / "references" / "vfx-library" / "catalog.json"
_URL_PREFIX = "/api/vfx-library/asset"


class VFXLibraryService:
    """Load, verify, and render the optional VFX reference library."""

    def __init__(
        self,
        library_root: str | Path = _DEFAULT_ROOT,
        catalog_path: str | Path = _DEFAULT_CATALOG,
    ) -> None:
        self.library_root = Path(library_root)
        self.catalog_path = Path(catalog_path)

    def _load_definition(self) -> dict[str, Any]:
        try:
            if not self.catalog_path.is_file():
                return {}
            data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("VFX library catalog unreadable (%s): %s", self.catalog_path, error)
            return {}

    def _resolve_asset(self, relative: str) -> Path | None:
        """Resolve a catalog-relative asset path safely inside the library root."""
        candidate = Path(relative)
        if not relative or candidate.is_absolute() or ".." in candidate.parts:
            return None
        resolved = (self.library_root / candidate).resolve()
        try:
            resolved.relative_to(self.library_root.resolve())
        except ValueError:
            return None
        return resolved

    def catalog(self) -> dict[str, Any]:
        """Return the verified catalog. Missing files are dropped; absence => unavailable."""
        definition = self._load_definition()
        raw_entries = definition.get("entries")
        entries_in = raw_entries if isinstance(raw_entries, list) else []
        verified: list[dict[str, Any]] = []
        for entry in entries_in:
            if not isinstance(entry, dict):
                continue
            asset = str(entry.get("asset") or "")
            resolved = self._resolve_asset(asset)
            if resolved is None or not resolved.is_file():
                continue  # verify-before-binding: skip anything not physically present
            verified.append(
                {
                    "category": str(entry.get("category") or "uncategorized"),
                    "asset": Path(asset).as_posix(),
                    "url": f"{_URL_PREFIX}?path={Path(asset).as_posix()}",
                    "fx_family": str(entry.get("fx_family") or ""),
                    "reusable": str(entry.get("reusable") or ""),
                    "exclude": str(entry.get("exclude") or ""),
                    "size_bytes": resolved.stat().st_size,
                }
            )
        categories = definition.get("categories")
        return {
            "available": bool(verified),
            "root": self.library_root.as_posix(),
            "version": str(definition.get("version") or ""),
            "reference_boundary": str(definition.get("reference_boundary") or ""),
            "categories": categories if isinstance(categories, list) else [],
            "entries": verified,
            "total": len(verified),
        }

    def asset_file(self, relative: str) -> Path | None:
        """Return a verified, traversal-safe absolute path for serving, or None."""
        resolved = self._resolve_asset(relative)
        if resolved is None or not resolved.is_file():
            return None
        return resolved

    def prompt_context(self) -> str:
        """Render a compact catalog block for agent system prompts; empty when unavailable."""
        snapshot = self.catalog()
        if not snapshot["available"]:
            return ""
        lines = [
            "VFX REFERENCE LIBRARY (optional, independent; verified candidates only):",
            "Verify each file before binding; prefer an existing FX family whose physical behavior matches; "
            "if no candidate fits, continue from project evidence and general VFX rules. Extract only reusable "
            "behavior, silhouette, material, light, particles, scale, occlusion, or environment interaction; reject "
            "source-specific identity, costume, location, framing, UI, text, and decoration. Official project assets "
            "and confirmed spatial relationships override every library image. Black-background assets are extraction "
            "references; their background must not remain in the final shot.",
        ]
        labels = {
            item.get("id"): item.get("label")
            for item in snapshot["categories"]
            if isinstance(item, dict)
        }
        by_category: dict[str, list[dict[str, Any]]] = {}
        for entry in snapshot["entries"]:
            by_category.setdefault(entry["category"], []).append(entry)
        for category, items in by_category.items():
            lines.append(f"[{labels.get(category, category)}]")
            for item in items:
                tag = item["fx_family"] or "(contextual reference)"
                line = f"- {item['asset']} {tag}: {item['reusable']}"
                if item["exclude"]:
                    line += f" | exclude: {item['exclude']}"
                lines.append(line)
        return "\n".join(lines)


vfx_library_service = VFXLibraryService()
