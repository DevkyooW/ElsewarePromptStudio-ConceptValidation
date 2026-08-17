"""
Elseware Prompt Studio - Configuration API
REST endpoints for GUI config management.
"""

import os
from time import perf_counter
from typing import Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from ..core.auth import CurrentUser, get_current_user, require_admin
from ..core.config import settings
from ..core.config_manager import config_manager
from ..core.config_schemas import MODULE_SCHEMA_REGISTRY, SCHEMA_REGISTRY
from ..services.user_service import user_service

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
    protocol: Literal["openai", "openai-chat", "openai-responses", "anthropic", "gemini"] = "openai-chat"
    endpoint: str = Field(default="", max_length=2048)
    use_full_endpoint: bool = False
    api_key: str = Field(default="", max_length=4096)
    models: dict[str, str] = Field(default_factory=dict, max_length=3)

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_be_http(cls, value: str) -> str:
        normalized = value.strip().rstrip("/")
        # 9Router requests deliberately send an empty form endpoint because
        # _effective_endpoint resolves the server-managed router URL later.
        if not normalized:
            return ""
        if not normalized.startswith(("https://", "http://")):
            raise ValueError("Endpoint must start with http:// or https://")
        return normalized


class ModelPromptTestRequest(ModelConnectionTestRequest):
    """An explicitly confirmed one-token hello request for providers without model listing."""

    model: str = Field(min_length=1, max_length=256)


def _effective_endpoint(request: ModelConnectionTestRequest) -> str:
    # Managed 9Router is resolved by the server. An empty endpoint retained in
    # an old personal-provider draft must not replace the internal connection.
    endpoint = (os.getenv("ROUTER_ENDPOINT") or settings.ROUTER_ENDPOINT) if request.mode == "9router" else request.endpoint
    endpoint = endpoint.strip().rstrip("/")
    if not endpoint:
        raise HTTPException(status_code=422, detail="Enter an endpoint before fetching models")
    return endpoint


def _personal_ai_config(user_id: str) -> dict:
    account = user_service.get_by_id(user_id)
    prefs = account.preferences if account else {}
    models = prefs.get("custom_provider_models") or {}
    custom_ready = bool(str(prefs.get("custom_provider_endpoint") or "").strip() and any(str(models.get(tier) or "").strip() for tier in ("tier_1", "tier_2", "tier_3")))
    effective_mode = "custom" if prefs.get("ai_provider_mode") == "custom" and custom_ready else "9router"
    return {"model_connection": {"mode": effective_mode, "name": prefs.get("custom_provider_name", "Personal LLM provider"),
            "protocol": prefs.get("custom_provider_protocol", "openai-chat"), "endpoint": prefs.get("custom_provider_endpoint", ""),
            "use_full_endpoint": bool(prefs.get("custom_provider_use_full_endpoint", False)),
            "api_key": prefs.get("custom_provider_api_key", "")},
            "model_tiers": {tier: {"model": models.get(tier, ""), "max_tokens": limit} for tier, limit in (("tier_1", 4096), ("tier_2", 8192), ("tier_3", 16384))}}


def _save_personal_ai_config(user_id: str, data: dict) -> None:
    connection = data.get("model_connection") or {}
    tiers = data.get("model_tiers") or {}
    if connection.get("mode", "custom") == "custom" and not any(str((tiers.get(tier) or {}).get("model", "")).strip() for tier in ("tier_1", "tier_2", "tier_3")):
        raise HTTPException(status_code=422, detail="At least one model is required for a custom LLM provider")
    user_service.update_preferences(user_id, {
        "ai_provider_mode": connection.get("mode", "custom"),
        "custom_provider_name": connection.get("name", "Personal LLM provider"),
        "custom_provider_protocol": connection.get("protocol", "openai-chat"),
        "custom_provider_endpoint": connection.get("endpoint", ""),
        "custom_provider_use_full_endpoint": bool(connection.get("use_full_endpoint", False)),
        "custom_provider_api_key": connection.get("api_key", ""),
        "custom_provider_models": {
            tier: (tiers.get(tier) or {}).get("model", "")
            for tier in ("tier_1", "tier_2", "tier_3")
        },
    })


def _models_url(endpoint: str) -> str:
    return f"{endpoint}/models" if endpoint.endswith("/v1") else f"{endpoint}/v1/models"


def _protocol_models_url(endpoint: str, protocol: str) -> str:
    if protocol == "gemini": return f"{endpoint}/models" if endpoint.endswith("/v1beta") else f"{endpoint}/v1beta/models"
    return _models_url(endpoint)


def _model_headers(request: ModelConnectionTestRequest) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    api_key = (settings.ROUTER_API_KEY or "") if request.mode == "9router" else request.api_key
    if request.protocol == "anthropic":
        if api_key:
            headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"
    elif request.protocol == "gemini":
        if api_key: headers["x-goog-api-key"] = api_key
    elif api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


# ==================== Config CRUD ====================


@router.get("/")
async def get_all_config(current_user: CurrentUser = Depends(get_current_user)):
    """Get all configuration (merged)."""
    try:
        all_config = config_manager.load_all()
        if not current_user.is_admin():
            all_config = {section: data for section, data in all_config.items() if section not in ADMIN_ONLY_SECTIONS}
            all_config["ai"] = _personal_ai_config(current_user.user_id)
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
    data = _personal_ai_config(current_user.user_id) if section == "ai" and not current_user.is_admin() and module is None else config_manager.load_section(section, module)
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
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Save a config section.
    Validates against schema before saving.
    Creates backup of previous version.
    """
    if section == "ai" and module is None and not current_user.is_admin():
        _save_personal_ai_config(current_user.user_id, request.data)
        return {"status": "saved", "section": section, "module": module}
    if not current_user.is_admin():
        raise HTTPException(status_code=403, detail="Administrator access required")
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
    _: CurrentUser = Depends(get_current_user),
):
    """Validate endpoint, credentials, and configured model IDs without generation."""
    endpoint = _effective_endpoint(request)
    if request.use_full_endpoint:
        headers = _model_headers(request)
        started = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True) as client:
                response = await client.options(endpoint, headers=headers)
        except httpx.TimeoutException:
            return {"connected": False, "models_verified": False, "message": "Connection timed out", "endpoint": endpoint}
        except httpx.HTTPError as error:
            return {"connected": False, "models_verified": False, "message": f"Connection failed: {error.__class__.__name__}", "endpoint": endpoint}
        latency_ms = round((perf_counter() - started) * 1000)
        if response.status_code in {401, 403}:
            return {"connected": False, "models_verified": False, "can_prompt_test": False, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": endpoint, "message": "Authentication was rejected by the model service"}
        reachable = response.is_success or response.is_redirect or response.status_code == 405
        return {"connected": reachable, "models_verified": False, "can_prompt_test": False, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": endpoint, "message": "Full inference Endpoint is reachable; add models manually" if reachable else "The full inference Endpoint did not accept a connectivity probe"}
    models_url = _protocol_models_url(endpoint, request.protocol)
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
        items = payload.get("models", []) if request.protocol == "gemini" else payload.get("data", [])
        available_models = {str(item.get("name") if request.protocol == "gemini" else item.get("id")) for item in items if isinstance(item, dict) and (item.get("name") or item.get("id"))}
        available_models |= {item.removeprefix("models/") for item in available_models}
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
        "can_prompt_test": bool(configured_models),
        "status_code": response.status_code,
        "latency_ms": latency_ms,
        "endpoint": models_url,
        "models": checks,
        "message": message,
    }


@router.post("/ai/models")
async def list_ai_models(
    request: ModelConnectionTestRequest,
    _: CurrentUser = Depends(get_current_user),
):
    """List models using the selected provider protocol without generating tokens."""
    endpoint = _effective_endpoint(request)
    if request.use_full_endpoint:
        return {"success": False, "models": [], "endpoint": endpoint, "message": "Automatic model discovery is unavailable for a full inference Endpoint; add the model manually"}
    url = _protocol_models_url(endpoint, request.protocol)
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
        items = payload.get("models", []) if request.protocol == "gemini" else payload.get("data", [])
        models = sorted({str(item.get("name") if request.protocol == "gemini" else item.get("id")).removeprefix("models/") for item in items if isinstance(item, dict) and (item.get("name") or item.get("id"))}, key=str.casefold)
    except ValueError:
        models = []
    if not models:
        return {"success": False, "models": [], "endpoint": url, "status_code": response.status_code, "latency_ms": latency_ms, "message": "The model service returned an empty model list"}
    return {"success": True, "models": models, "endpoint": url, "status_code": response.status_code, "latency_ms": latency_ms}


@router.post("/ai/test-prompt")
async def test_ai_prompt(
    request: ModelPromptTestRequest,
    _: CurrentUser = Depends(get_current_user),
):
    """Verify a concrete model through metadata only; never generate or consume tokens."""
    endpoint = _effective_endpoint(request)
    if request.use_full_endpoint:
        return {"success": False, "models": [], "endpoint": endpoint, "message": "Automatic model discovery is unavailable for a full inference Endpoint; add the model manually"}
    model = request.model.removeprefix("models/")
    if request.protocol == "gemini": url = f"{endpoint}/models/{model}" if endpoint.endswith("/v1beta") else f"{endpoint}/v1beta/models/{model}"
    else: url = f"{_models_url(endpoint)}/{model}"

    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True) as client:
            response = await client.get(url, headers=_model_headers(request))
    except httpx.TimeoutException:
        return {"responded": False, "message": "Zero-token model test timed out after 15 seconds", "endpoint": url}
    except httpx.HTTPError as error:
        return {"responded": False, "message": f"Hello test failed: {error.__class__.__name__}", "endpoint": url}

    latency_ms = round((perf_counter() - started) * 1000)
    if not response.is_success:
        return {"responded": False, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": url, "message": "The model metadata test was rejected"}
    return {"responded": True, "status_code": response.status_code, "latency_ms": latency_ms, "endpoint": url, "preview": request.model, "message": "The model is callable according to its metadata endpoint; zero tokens were generated"}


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
