"""
Elseware Prompt Studio - Configuration API
REST endpoints for GUI config management.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..core.auth import CurrentUser, get_current_user, require_admin
from ..core.config_manager import config_manager
from ..core.config_schemas import MODULE_SCHEMA_REGISTRY, SCHEMA_REGISTRY

router = APIRouter(
    prefix="/api/config",
    tags=["config"],
    dependencies=[Depends(get_current_user)],
)


class ConfigSaveRequest(BaseModel):
    """Request body for saving config."""

    data: dict
    validate: bool = True


class ConflictResolution(BaseModel):
    """Request body for resolving a conflict."""

    section: str
    use_file: bool = True


class ValidationRequest(BaseModel):
    """Request body for dry-run validation."""

    section: str
    data: dict
    module: Optional[str] = None


# ==================== Config CRUD ====================


@router.get("/")
async def get_all_config():
    """Get all configuration (merged)."""
    try:
        all_config = config_manager.load_all()
        return {
            "sections": all_config,
            "files": config_manager.list_files(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files")
async def list_config_files():
    """List all config files with metadata."""
    return {"files": config_manager.list_files()}


@router.get("/guide")
async def get_config_guide():
    """Return CONFIG-GUIDE.md content."""
    return {"content": config_manager.get_guide()}


# ==================== Section Operations ====================


@router.get("/{section}")
async def get_section(section: str, module: Optional[str] = None):
    """Get a single config section."""
    data = config_manager.load_section(section, module)
    if not data:
        # Check if schema exists (section is valid but file may be empty)
        if module:
            schema = MODULE_SCHEMA_REGISTRY.get(module)
        else:
            schema = SCHEMA_REGISTRY.get(section)

        if schema:
            data = schema().model_dump()
        else:
            raise HTTPException(
                status_code=404,
                detail=f"Config section not found: {section}",
            )

    return {
        "section": section,
        "module": module,
        "data": data,
    }


@router.put("/{section}")
async def save_section(
    section: str,
    request: ConfigSaveRequest,
    module: Optional[str] = None,
    _: CurrentUser = Depends(require_admin),
):
    """
    Save a config section.
    Validates against schema before saving.
    Creates backup of previous version.
    """
    # Check schema exists
    if module:
        schema = MODULE_SCHEMA_REGISTRY.get(module)
    else:
        schema = SCHEMA_REGISTRY.get(section)

    if not schema:
        raise HTTPException(
            status_code=404,
            detail=f"Config section not found: {section}",
        )

    # Validate and save
    errors = config_manager.save(
        section=section,
        data=request.data,
        module=module,
        validate=request.validate,
    )

    if errors:
        raise HTTPException(
            status_code=422,
            detail={"message": "Validation failed", "errors": errors},
        )

    return {
        "status": "saved",
        "section": section,
        "module": module,
    }


@router.get("/{section}/schema")
async def get_section_schema(section: str, module: Optional[str] = None):
    """Get JSON schema for a config section (for GUI form generation)."""
    schema = config_manager.get_schema(section, module)
    if not schema:
        raise HTTPException(
            status_code=404,
            detail=f"Schema not found for section: {section}",
        )
    return {"section": section, "module": module, "schema": schema}


# ==================== Validation ====================


@router.post("/validate")
async def validate_config(request: ValidationRequest):
    """Dry-run validation of config data."""
    errors = config_manager.validate(request.section, request.data, request.module)
    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }


# ==================== Conflict Resolution ====================


@router.get("/conflicts")
async def get_conflicts():
    """Detect config conflicts between files and in-memory cache."""
    conflicts = config_manager.detect_conflicts()
    return {
        "conflicts": [
            {
                "section": c.section,
                "file_path": str(c.file_path),
                "detected_at": c.detected_at.isoformat(),
            }
            for c in conflicts
        ]
    }


@router.post("/conflicts/resolve")
async def resolve_conflict(
    resolution: ConflictResolution,
    _: CurrentUser = Depends(require_admin),
):
    """Resolve a config conflict."""
    conflicts = config_manager.detect_conflicts()
    target = None

    for c in conflicts:
        if c.section == resolution.section:
            target = c
            break

    if not target:
        raise HTTPException(
            status_code=404,
            detail=f"No conflict found for section: {resolution.section}",
        )

    config_manager.resolve_conflict(target, use_file=resolution.use_file)

    return {
        "status": "resolved",
        "section": resolution.section,
        "used": "file" if resolution.use_file else "memory",
    }


# ==================== Schema Registry ====================


@router.get("/schemas/list")
async def list_schemas():
    """List all available config schemas."""
    return {
        "global_schemas": list(SCHEMA_REGISTRY.keys()),
        "module_schemas": list(MODULE_SCHEMA_REGISTRY.keys()),
    }
