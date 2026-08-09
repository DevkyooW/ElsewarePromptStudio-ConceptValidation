"""
Elseware Prompt Studio - Configuration API
REST endpoints for GUI config management.
"""

from time import perf_counter
from typing import Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from ..core.auth import CurrentUser, get_current_user, require_admin
from ..core.config import settings
from ..core.config_manager import config_manager
from ..core.config_schemas import MODULE_SCHEMA_REGISTRY, SCHEMA_REGISTRY

router = APIRouter(
    prefix="/api/config",
    tags=["config"],
    dependencies=[Depends(get_current_user)],
)

ADMIN_ONLY_SECTIONS = {"database", "redis", "security", "storage", "agents", "imagegen"}


def _require_section_access(section: str, current_user: CurrentUser, module: Optional[str] = None) -> None:
    if module is None and section in ADMIN_ONLY_SECTIONS and not current_user.is_admin():
        raise HTTPException(status_code=403, detail="Administrator access required for this configuration section")


def _visible_config_files(current_user: CurrentUser) -> list[dict]:
    files = config_manager.list_files()
    if current_user.is_admin():
        return files
    return [item for item in files if item.get("type") == "module" or item.get("name") not in ADMIN_ONLY_SECTIONS]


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


class ModelConnectionTestRequest(BaseModel):
    """A no-generation model connection test requested by an administrator."""

    mode: Literal["9router", "custom"] = "custom"
    protocol: Literal["openai", "anthropic"] = "openai"
    endpoint: str = Field(min_length=1, max_length=2048)
    api_key: str = Field(default="", max_length=4096)
    models: dict[str, str] = Field(default_factory=dict, max_length=3)

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_be_http(cls, value: str) -> str:
        normalized = value.strip().rstrip("/")
        if not normalized.startswith(("https://", "http://")):
            raise ValueError("Endpoint must start with http:// or https://")
        return normalized


class ModelPromptTestRequest(ModelConnectionTestRequest):
    """An explicitly confirmed one-token hello request for providers without model listing."""

    model: str = Field(min_length=1, max_length=256)


def _effective_endpoint(request: ModelConnectionTestRequest) -> str:
    return settings.ROUTER_ENDPOINT.rstrip("/") if request.mode == "9router" else request.endpoint


def _models_url(endpoint: str) -> str:
    return f"{endpoint}/models" if endpoint.endswith("/v1") else f"{endpoint}/v1/models"


def _model_headers(request: ModelConnectionTestRequest) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if request.protocol == "anthropic":
        if request.api_key:
            headers["x-api-key"] = request.api_key
        headers["anthropic-version"] = "2023-06-01"
    elif request.api_key:
        headers["Authorization"] = f"Bearer {request.api_key}"
    return headers


# ==================== Config CRUD ====================


@router.get("/")
async def get_all_config(current_user: CurrentUser = Depends(get_current_user)):
    """Get all configuration (merged)."""
    try:
        all_config = config_manager.load_all()
        if not current_user.is_admin():
            all_config = {section: data for section, data in all_config.items() if section not in ADMIN_ONLY_SECTIONS}
        return {
            "sections": all_config,
            "files": _visible_config_files(current_user),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files")
async def list_config_files(current_user: CurrentUser = Depends(get_current_user)):
    """List all config files with metadata."""
    return {"files": _visible_config_files(current_user)}


@router.get("/guide")
async def get_config_guide():
    """Return CONFIG-GUIDE.md content."""
    return {"content": config_manager.get_guide()}


# ==================== Section Operations ====================


@router.get("/{section}")
async def get_section(section: str, module: Optional[str] = None, current_user: CurrentUser = Depends(get_current_user)):
    _require_section_access(section, current_user, module)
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
async def get_section_schema(section: str, module: Optional[str] = None, current_user: CurrentUser = Depends(get_current_user)):
    _require_section_access(section, current_user, module)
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
async def validate_config(request: ValidationRequest, current_user: CurrentUser = Depends(get_current_user)):
    """Dry-run validation of config data."""
    _require_section_access(request.section, current_user, request.module)
    errors = config_manager.validate(request.section, request.data, request.module)
    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }


@router.post("/ai/test-connection")
async def test_ai_connection(
    request: ModelConnectionTestRequest,
    _: CurrentUser = Depends(require_admin),
):
    """Validate endpoint, credentials, and configured model IDs without generation."""
    endpoint = _effective_endpoint(request)
    models_url = _models_url(endpoint)
    headers = _model_headers(request)

    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True) as client:
            response = await client.get(models_url, headers=headers)
    except httpx.TimeoutException:
        return {"connected": False, "models_verified": False, "message": "Connection timed out", "endpoint": models_url}
    except httpx.HTTPError as error:
        return {"connected": False, "models_verified": False, "message": f"Connection failed: {error.__class__.__name__}", "endpoint": models_url}

    latency_ms = round((perf_counter() - started) * 1000)
    if response.status_code in {401, 403}:
        return {"connected": False, "models_verified": False, "can_prompt_test": False, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": models_url, "message": "Authentication was rejected by the model service"}
    if not response.is_success:
        return {"connected": False, "models_verified": False, "can_prompt_test": bool(request.models), "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": models_url, "message": "The model service did not accept a zero-token model-list request"}

    try:
        payload = response.json()
        available_models = {str(item.get("id")) for item in payload.get("data", []) if isinstance(item, dict) and item.get("id")}
    except ValueError:
        available_models = set()
    configured_models = {tier: model for tier, model in request.models.items() if model.strip()}
    checks = [
        {"tier": tier, "model": model, "available": model in available_models}
        for tier, model in configured_models.items()
    ]
    models_verified = bool(available_models)
    if not models_verified:
        message = "Endpoint and credentials responded, but no model list was returned; no generation was attempted"
    elif all(item["available"] for item in checks):
        message = "Endpoint, credentials, and configured models are available"
    else:
        message = "Endpoint and credentials are available, but one or more configured models were not returned"
    return {
        "connected": True,
        "models_verified": models_verified,
        "can_prompt_test": bool(configured_models) and (not models_verified or not all(item["available"] for item in checks)),
        "status_code": response.status_code,
        "latency_ms": latency_ms,
        "endpoint": models_url,
        "models": checks,
        "message": message,
    }


@router.post("/ai/models")
async def list_ai_models(
    request: ModelConnectionTestRequest,
    _: CurrentUser = Depends(require_admin),
):
    """List models using the selected provider protocol without generating tokens."""
    endpoint = _effective_endpoint(request)
    url = _models_url(endpoint)
    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True) as client:
            response = await client.get(url, headers=_model_headers(request))
    except httpx.TimeoutException:
        return {"success": False, "models": [], "endpoint": url, "message": "Model list request timed out"}
    except httpx.HTTPError as error:
        return {"success": False, "models": [], "endpoint": url, "message": f"Model list request failed: {error.__class__.__name__}"}

    latency_ms = round((perf_counter() - started) * 1000)
    if not response.is_success:
        return {"success": False, "models": [], "endpoint": url, "status_code": response.status_code, "latency_ms": latency_ms, "message": "The model service did not return a model list"}
    try:
        payload = response.json()
        models = sorted({str(item.get("id")) for item in payload.get("data", []) if isinstance(item, dict) and item.get("id")}, key=str.casefold)
    except ValueError:
        models = []
    if not models:
        return {"success": False, "models": [], "endpoint": url, "status_code": response.status_code, "latency_ms": latency_ms, "message": "The model service returned an empty model list"}
    return {"success": True, "models": models, "endpoint": url, "status_code": response.status_code, "latency_ms": latency_ms}


@router.post("/ai/test-prompt")
async def test_ai_prompt(
    request: ModelPromptTestRequest,
    _: CurrentUser = Depends(require_admin),
):
    """Run one explicit, minimal hello request after zero-token verification is unavailable."""
    endpoint = _effective_endpoint(request)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if request.protocol == "anthropic":
        if request.api_key:
            headers["x-api-key"] = request.api_key
        headers["anthropic-version"] = "2023-06-01"
        url = f"{endpoint}/messages" if endpoint.endswith("/v1") else f"{endpoint}/v1/messages"
        payload = {"model": request.model, "max_tokens": 1, "messages": [{"role": "user", "content": "hello"}]}
    else:
        url = f"{endpoint}/chat/completions" if endpoint.endswith("/v1") else f"{endpoint}/v1/chat/completions"
        if request.api_key:
            headers["Authorization"] = f"Bearer {request.api_key}"
        payload = {
            "model": request.model,
            "messages": [{"role": "user", "content": "hello"}],
            "max_tokens": 1,
            "temperature": 0,
            "stream": False,
            "reasoning_effort": "none",
        }

    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True) as client:
            response = await client.post(url, json=payload, headers=headers)
    except httpx.TimeoutException:
        return {"responded": False, "message": "Hello test timed out after 15 seconds", "endpoint": url}
    except httpx.HTTPError as error:
        return {"responded": False, "message": f"Hello test failed: {error.__class__.__name__}", "endpoint": url}

    latency_ms = round((perf_counter() - started) * 1000)
    if not response.is_success:
        return {"responded": False, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": url, "message": "The model service rejected the hello test"}
    try:
        body = response.json()
        if request.protocol == "anthropic":
            preview = "".join(str(block.get("text", "")) for block in body.get("content", []) if isinstance(block, dict)).strip()
        else:
            content = (body.get("choices") or [{}])[0].get("message", {}).get("content", "")
            preview = content if isinstance(content, str) else str(content)
    except ValueError:
        preview = ""
    return {"responded": True, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": url, "preview": preview[:120], "message": "The model returned a response to the one-token hello test"}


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
