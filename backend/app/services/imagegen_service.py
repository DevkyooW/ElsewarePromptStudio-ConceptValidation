"""Third-party image-generation client (OpenAI-compatible).

Modeled after the approach used by Anionex/banana-slides: plain HTTP calls to
an image endpoint, fully decoupled from the chat/agent LLM. The agent models
configured elsewhere often cannot read or generate images, so this service
handles request/response only. Prompts may be typed manually, produced by the
agent, or refined by hand after the agent drafts them.
"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from ..core.config_manager import config_manager

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 30 * 1024 * 1024
_GENERATIONS_PATH = "/images/generations"
_EDITS_PATH = "/images/edits"


class ImageGenError(Exception):
    """Raised when the image-generation request cannot be fulfilled."""


@dataclass
class ImageGenResult:
    data: bytes
    media_type: str = "image/png"
    revised_prompt: str = ""


def media_type_from_bytes(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


class ImageGenService:
    """Resolves image-model connections and calls third-party image APIs."""

    def admin_config(self) -> dict[str, Any]:
        config = config_manager.load_section("imagegen") or {}
        return {
            "enabled": bool(config.get("enabled", True)),
            "endpoint": str(config.get("endpoint", "") or "").strip().rstrip("/"),
            "api_key": str(config.get("api_key", "") or "").strip(),
            "model": str(config.get("model", "") or "").strip(),
            "size": str(config.get("size", "1024x1024") or "1024x1024").strip(),
            "images_per_request": int(config.get("images_per_request", 1) or 1),
            "timeout_seconds": int(config.get("timeout_seconds", 120) or 120),
            "use_edit_endpoint_with_references": bool(
                config.get("use_edit_endpoint_with_references", True)
            ),
        }

    def resolve_connection(self, preferences: dict[str, Any] | None = None) -> dict[str, Any]:
        """Effective connection for a user.

        A user's personal endpoint/key/model override their preferences;
        otherwise the admin-configured default applies. Admin keys are never
        leaked: status views only report whether something is configured.
        """
        admin = self.admin_config()
        prefs = preferences or {}
        if str(prefs.get("imagegen_mode", "default")) == "custom":
            endpoint = str(prefs.get("imagegen_endpoint", "") or "").strip().rstrip("/")
            model = str(prefs.get("imagegen_model", "") or "").strip()
            api_key = str(prefs.get("imagegen_api_key", "") or "").strip()
            if not endpoint or not model:
                raise ImageGenError("Personal image model connection is incomplete")
            return {
                "source": "custom",
                "endpoint": endpoint,
                "api_key": api_key,
                "model": model,
                "size": admin["size"],
                "images_per_request": admin["images_per_request"],
                "timeout_seconds": admin["timeout_seconds"],
                "use_edit_endpoint_with_references": admin["use_edit_endpoint_with_references"],
            }
        if not admin["enabled"]:
            raise ImageGenError("Image generation is disabled by the administrator")
        if not admin["endpoint"] or not admin["model"]:
            raise ImageGenError("No image model is configured")
        return {**admin, "source": "default"}

    def connection_status(self, preferences: dict[str, Any] | None = None) -> dict[str, Any]:
        """Masked summary for the UI: never exposes API keys."""
        admin = self.admin_config()
        prefs = preferences or {}
        custom = str(prefs.get("imagegen_mode", "default")) == "custom"
        if custom:
            configured = bool(
                str(prefs.get("imagegen_endpoint", "") or "").strip()
                and str(prefs.get("imagegen_model", "") or "").strip()
            )
            return {
                "source": "custom",
                "configured": configured,
                "endpoint": str(prefs.get("imagegen_endpoint", "") or "").strip(),
                "model": str(prefs.get("imagegen_model", "") or "").strip(),
                "admin_configured": bool(admin["endpoint"] and admin["model"] and admin["enabled"]),
                "size": admin["size"],
                "images_per_request": admin["images_per_request"],
            }
        return {
            "source": "default",
            "configured": bool(admin["enabled"] and admin["endpoint"] and admin["model"]),
            "endpoint": admin["endpoint"],
            "model": admin["model"],
            "admin_configured": bool(admin["endpoint"] and admin["model"] and admin["enabled"]),
            "size": admin["size"],
            "images_per_request": admin["images_per_request"],
        }

    async def generate(
        self,
        connection: dict[str, Any],
        prompt: str,
        *,
        count: int = 1,
        size: str | None = None,
        reference_paths: list[Path] | None = None,
    ) -> list[ImageGenResult]:
        """Request images from the configured third-party endpoint.

        Without references this calls ``/images/generations``; with reference
        images it calls ``/images/edits`` (multipart) when enabled. Endpoints
        that already include the operation path are used verbatim.
        """
        prompt = prompt.strip()
        if not prompt:
            raise ImageGenError("Prompt is required")
        count = max(1, min(int(count or 1), 4))
        endpoint = str(connection["endpoint"]).rstrip("/")
        use_edits = bool(connection.get("use_edit_endpoint_with_references", True))
        references = [path for path in (reference_paths or []) if path and path.exists()]
        if references and use_edits and not endpoint.endswith(_EDITS_PATH):
            if endpoint.endswith(_GENERATIONS_PATH):
                endpoint = endpoint[: -len(_GENERATIONS_PATH)] + _EDITS_PATH
            elif not endpoint.endswith("/v1") and "/v1" not in endpoint:
                endpoint = f"{endpoint}/v1{_EDITS_PATH}"
            else:
                endpoint = f"{endpoint}{_EDITS_PATH}"
        elif not endpoint.endswith(_GENERATIONS_PATH):
            if endpoint.endswith(_EDITS_PATH):
                endpoint = endpoint[: -len(_EDITS_PATH)] + _GENERATIONS_PATH
            elif not endpoint.endswith("/v1") and "/v1" not in endpoint:
                endpoint = f"{endpoint}/v1{_GENERATIONS_PATH}"
            else:
                endpoint = f"{endpoint}{_GENERATIONS_PATH}"
        headers: dict[str, str] = {}
        api_key = str(connection.get("api_key") or "")
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": connection["model"],
            "prompt": prompt[:16000],
            "n": count,
            "size": size or connection.get("size") or "1024x1024",
        }
        timeout = httpx.Timeout(float(connection.get("timeout_seconds", 120)))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            if references and use_edits:
                files: list[tuple[str, tuple[str, bytes, str]]] = []
                for index, path in enumerate(references[:4]):
                    data = path.read_bytes()
                    if len(data) > MAX_IMAGE_BYTES:
                        raise ImageGenError(f"Reference image too large: {path.name}")
                    files.append(
                        ("image[]" if len(references) > 1 else "image",
                         (path.name, data, media_type_from_bytes(data)))
                    )
                response = await client.post(
                    endpoint, data=payload, files=files, headers=headers
                )
            else:
                response = await client.post(endpoint, json=payload, headers=headers)
        if response.status_code >= 400:
            detail = response.text[:800]
            raise ImageGenError(f"Image model returned HTTP {response.status_code}: {detail}")
        try:
            body = response.json()
        except ValueError as error:
            raise ImageGenError("Image model returned a non-JSON response") from error
        return await self._parse_images(body, client_timeout=timeout)

    async def _parse_images(self, body: dict[str, Any], *, client_timeout: httpx.Timeout) -> list[ImageGenResult]:
        entries = body.get("data") or body.get("images") or []
        results: list[ImageGenResult] = []
        async with httpx.AsyncClient(timeout=client_timeout, follow_redirects=True) as client:
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                revised = str(entry.get("revised_prompt") or "")
                b64 = entry.get("b64_json") or entry.get("b64")
                if b64:
                    try:
                        data = base64.b64decode(b64)
                    except Exception as error:  # noqa: BLE001 - report provider payload issues
                        raise ImageGenError("Invalid base64 image payload") from error
                    if len(data) > MAX_IMAGE_BYTES:
                        raise ImageGenError("Image payload exceeds size limit")
                    results.append(ImageGenResult(data=data, media_type=media_type_from_bytes(data), revised_prompt=revised))
                    continue
                url = entry.get("url")
                if url:
                    fetched = await client.get(str(url))
                    if fetched.status_code >= 400:
                        raise ImageGenError(f"Image URL returned HTTP {fetched.status_code}")
                    data = fetched.content
                    if len(data) > MAX_IMAGE_BYTES:
                        raise ImageGenError("Image payload exceeds size limit")
                    content_type = fetched.headers.get("content-type", "").split(";")[0].strip()
                    results.append(
                        ImageGenResult(
                            data=data,
                            media_type=content_type if content_type.startswith("image/") else media_type_from_bytes(data),
                            revised_prompt=revised,
                        )
                    )
        if not results:
            raise ImageGenError("Image model returned no images")
        return results


imagegen_service = ImageGenService()