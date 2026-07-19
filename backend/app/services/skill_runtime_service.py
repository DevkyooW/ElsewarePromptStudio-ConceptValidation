"""Versioned Skill package loader used by project Agent workflows."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class SkillPackage:
    skill_id: str
    title: str
    version: str
    stages: tuple[str, ...]
    instructions: str
    references: tuple[tuple[str, str], ...]
    manifest: dict[str, Any]
    digest: str

    def snapshot(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "title": self.title,
            "version": self.version,
            "digest": self.digest,
            "stages": list(self.stages),
        }

    def prompt_context(self) -> str:
        references = "\n\n".join(f"REFERENCE: {name}\n{content}" for name, content in self.references)
        return f"SKILL PACKAGE {self.skill_id}@{self.version} ({self.digest[:12]})\n\n{self.instructions}" + (f"\n\n{references}" if references else "")


class SkillRuntimeService:
    def __init__(self, skills_dir: str | Path = "skills") -> None:
        self.skills_dir = Path(skills_dir)

    def load(self, skill_id: str, *, stage: str | None = None) -> SkillPackage:
        if not skill_id or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for character in skill_id):
            raise ValueError("Invalid Skill ID")
        directory = self.skills_dir / skill_id
        instructions_path = directory / "SKILL.md"
        manifest_path = directory / "manifest.yaml"
        if not instructions_path.exists():
            raise ValueError(f"Skill not found: {skill_id}")
        instructions = instructions_path.read_text(encoding="utf-8")
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        manifest = manifest if isinstance(manifest, dict) else {}
        declared_id = str(manifest.get("id") or skill_id)
        if declared_id != skill_id:
            raise ValueError(f"Skill manifest ID mismatch: {declared_id}")
        stages = tuple(str(item) for item in manifest.get("stages", ["script_breakdown"]))
        if stage and stage not in stages:
            raise ValueError(f"Skill '{skill_id}' does not support stage '{stage}'")
        reference_items: list[tuple[str, str]] = []
        for relative in manifest.get("references", []):
            relative_path = Path(str(relative))
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise ValueError("Skill reference must stay inside its package")
            path = directory / relative_path
            if path.is_file():
                reference_items.append((relative_path.as_posix(), path.read_text(encoding="utf-8")))
        digest_source = yaml.safe_dump(manifest, allow_unicode=True, sort_keys=True) + "\n" + instructions
        for name, content in reference_items:
            digest_source += f"\n{name}\n{content}"
        digest = hashlib.sha256(digest_source.encode("utf-8")).hexdigest()
        title = str(manifest.get("title") or next((line[2:].strip() for line in instructions.splitlines() if line.startswith("# ")), skill_id))
        return SkillPackage(
            skill_id=skill_id,
            title=title,
            version=str(manifest.get("version") or "0.0.0-legacy"),
            stages=stages,
            instructions=instructions,
            references=tuple(reference_items),
            manifest=manifest,
            digest=digest,
        )

    def list(self) -> list[dict[str, Any]]:
        packages: list[dict[str, Any]] = []
        if not self.skills_dir.exists():
            return packages
        for path in sorted(self.skills_dir.glob("*/SKILL.md")):
            try:
                packages.append(self.load(path.parent.name).snapshot())
            except (OSError, ValueError, yaml.YAMLError):
                continue
        return packages


skill_runtime_service = SkillRuntimeService()
