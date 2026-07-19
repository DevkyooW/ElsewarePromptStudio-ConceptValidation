"""Skill-derived production defaults for project context."""

from __future__ import annotations

from copy import deepcopy


_SKILL_BASELINE = {
    "seedance_version": "2.0",
    "frame_rate": "24fps",
    "dialogue_language": "English",
    "camera_body": "ARRI Alexa 35",
    "lens_package": "ARRI Signature Prime",
    "media_type": "live_action",
    "color_style": "Medium saturation",
    "tonal_style": "Medium contrast, natural tonal response",
    "sound_direction": "No background music",
    "genres": [],
    "reference_works": [],
    "negative_directions": [
        "image collapse",
        "low-resolution blur",
        "subject disappearance",
        "chaotic composition",
        "overexposure",
        "underexposure",
        "noise",
        "compression artifacts",
    ],
}

_PROJECT_PRESETS = {
    "vertical_drama": {"preset_id": "seedance_vertical_drama", "aspect_ratio": "9:16"},
    "horizontal_drama": {"preset_id": "seedance_horizontal_drama", "aspect_ratio": "16:9"},
    "film": {"preset_id": "cinematic_film", "aspect_ratio": "2.39:1"},
    "short": {"preset_id": "cinematic_short", "aspect_ratio": "16:9"},
}


def project_production_preset(project_type: str) -> dict:
    """Return an isolated preset so callers can safely customize it."""
    production = deepcopy(_SKILL_BASELINE)
    production.update(_PROJECT_PRESETS.get(project_type, _PROJECT_PRESETS["vertical_drama"]))
    return production


def project_config_with_defaults(config: dict | None, project_type: str) -> dict:
    """Fill missing production attributes while preserving explicit blank values."""
    result = deepcopy(config or {})
    supplied = result.get("production")
    production = project_production_preset(project_type)
    if isinstance(supplied, dict):
        production.update(supplied)
    result["production"] = production
    return result
