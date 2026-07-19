"""Compile project settings and source-fidelity policy for every Skill run."""

from __future__ import annotations

import json
from typing import Any

from ..core.project_presets import project_working_language
from .project_service import project_service
from .workspace_service import workspace_service


class ProjectContractService:
    CONTRACT_VERSION = "1.0"

    def build(self, project_id: str) -> dict[str, Any]:
        project = project_service.get_project(project_id)
        if not project:
            raise ValueError("Project not found")
        workspace = workspace_service.load(project_id)
        config = project.config or {}
        return {
            "contract_version": self.CONTRACT_VERSION,
            "project_id": project_id,
            "project_type": project.project_type,
            "working_language": project_working_language(config),
            "production": config.get("production", {}),
            "active_script_revision_id": workspace.get("active_script_revision_id"),
            "source_fidelity": {
                "immutable_source": True,
                "exact_tokens": ["character_name", "dialogue"],
                "variant_preserving_entities": ["scene", "special_term"],
                "rules": [
                    "Never modify an immutable script revision.",
                    "Copy character names and dialogue character-for-character from their source occurrence.",
                    "Scene descriptions and special terms may have multiple source variants referring to one entity.",
                    "An Agent may propose entity mappings, but must retain every original variant and occurrence.",
                    "Do not silently replace source wording with a canonical label; applying a mapping requires review.",
                ],
            },
        }

    def render(self, project_id: str) -> tuple[str, str, dict[str, Any]]:
        contract = self.build(project_id)
        language = contract["working_language"]
        language_name = "Simplified Chinese" if language == "zh-CN" else "English"
        policy = contract["source_fidelity"]
        text = (
            f"PROJECT CONTRACT VERSION: {contract['contract_version']}\n"
            f"PROJECT WORKING LANGUAGE: {language_name}. Write derived analysis and production material in this language.\n"
            "SOURCE-FIDELITY RED LINE:\n"
            "- The active script revision is authoritative and immutable.\n"
            "- Character names and dialogue are exact source tokens: never translate, normalize, paraphrase, or replace them.\n"
            "- Scene descriptions/headings and story-specific terms are variant-preserving entities. Different source "
            "wordings may refer to the same entity. Preserve each wording at its occurrence; you may propose a mapping "
            "but may not rewrite the source or silently force one canonical phrase.\n"
            "- When uncertain, preserve the quoted source wording and mark the relationship as uncertain.\n"
            f"PROJECT PRODUCTION CONFIGURATION:\n{json.dumps(contract['production'], ensure_ascii=False, indent=2)}\n"
            f"MACHINE-READABLE FIDELITY POLICY:\n{json.dumps(policy, ensure_ascii=False, indent=2)}"
        )
        return language, text, contract


project_contract_service = ProjectContractService()
