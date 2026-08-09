"""Image Generation Hub — multi-provider image generation service.

Supports OpenAI Chat Completions, OpenAI Responses API, Gemini native,
and Zizo skill for reference image search. Providers are configured
independently from the main agent model connection.
"""

from __future__ import annotations

import base64
import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import httpx

from ..core.config_manager import config_manager

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 30 * 1024 * 1024
MAX_REFERENCES = 10
MAX_MODELS_PER_PROVIDER = 10
HUB_CONFIG_SECTION = "imagegen-hub"
DATA_DIR = Path("data/imagegen-hub")


def _ensure_data_dir() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def media_type_from_bytes(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


class ImageGenHubError(Exception):
    """Raised when the image generation hub request fails."""


@dataclass
class ImageGenResult:
    data: bytes
    media_type: str = "image/png"
    revised_prompt: str = ""


@dataclass
class ProviderConfig:
    provider_id: str = ""
    name: str = ""
    protocol: str = "openai-chat"  # openai-chat, openai-responses, gemini
    endpoint: str = ""
    api_key: str = ""
    models: list[str] = field(default_factory=list)
    extra_headers: dict[str, str] = field(default_factory=dict)
    extra_params: dict[str, Any] = field(default_factory=dict)
    preset: str = ""
    use_full_endpoint: bool = False
    model_capabilities: dict[str, dict[str, bool]] = field(default_factory=dict)


class ImageGenHubService:
    """Multi-provider image generation service."""

    # ==================== Config ====================

    def _load_config(self) -> dict[str, Any]:
        return config_manager.load_section(HUB_CONFIG_SECTION) or {}

    def _save_config(self, data: dict[str, Any]) -> list[str]:
        return config_manager.save(HUB_CONFIG_SECTION, data, validate=False)

    def list_providers(self) -> list[dict[str, Any]]:
        config = self._load_config()
        providers = config.get("providers", [])
        result = []
        for p in providers:
            result.append({
                "provider_id": p.get("provider_id", ""),
                "name": p.get("name", ""),
                "protocol": p.get("protocol", "openai-chat"),
                "endpoint": p.get("endpoint", ""),
                "has_api_key": bool(p.get("api_key")),
                "models": p.get("models", []),
                "preset": p.get("preset", ""),
                "use_full_endpoint": bool(p.get("use_full_endpoint", False)),
                "model_capabilities": p.get("model_capabilities", {}),
                "access_control": p.get("access_control", {"server_wide": True, "user_ids": [], "groups": [], "models": {}}),
                "owner_id": p.get("owner_id", ""),
            })
        return result

    def get_provider(self, provider_id: str) -> Optional[dict[str, Any]]:
        config = self._load_config()
        for p in config.get("providers", []):
            if p.get("provider_id") == provider_id:
                return {
                    "provider_id": p["provider_id"],
                    "name": p.get("name", ""),
                    "protocol": p.get("protocol", "openai-chat"),
                    "endpoint": p.get("endpoint", ""),
                    "has_api_key": bool(p.get("api_key")),
                    "models": p.get("models", []),
                    "preset": p.get("preset", ""),
                    "use_full_endpoint": bool(p.get("use_full_endpoint", False)),
                    "model_capabilities": p.get("model_capabilities", {}),
                    "access_control": p.get("access_control", {"server_wide": True, "user_ids": [], "groups": [], "models": {}}),
                    "owner_id": p.get("owner_id", ""),
                }
        return None

    def _resolve_provider(self, provider_id: str) -> ProviderConfig:
        config = self._load_config()
        for p in config.get("providers", []):
            if p.get("provider_id") == provider_id:
                return ProviderConfig(
                    provider_id=p["provider_id"],
                    name=p.get("name", ""),
                    protocol=p.get("protocol", "openai-chat"),
                    endpoint=p.get("endpoint", "").rstrip("/"),
                    api_key=p.get("api_key", ""),
                    models=p.get("models", []),
                    extra_headers=p.get("extra_headers", {}),
                    extra_params=p.get("extra_params", {}),
                    preset=p.get("preset", ""),
                    use_full_endpoint=bool(p.get("use_full_endpoint", False)),
                    model_capabilities=p.get("model_capabilities", {}),
                )
        raise ImageGenHubError(f"Provider not found: {provider_id}")

    def add_provider(self, data: dict[str, Any]) -> dict[str, Any]:
        config = self._load_config()
        providers = config.get("providers", [])
        provider_id = data.get("provider_id") or str(uuid.uuid4())[:8]
        # Check duplicate
        for p in providers:
            if p.get("provider_id") == provider_id:
                raise ImageGenHubError(f"Provider already exists: {provider_id}")
        models = list(dict.fromkeys(model.strip() for model in data.get("models", []) if model.strip()))
        if not models:
            raise ImageGenHubError("At least one model is required")
        if len(models) > MAX_MODELS_PER_PROVIDER:
            raise ImageGenHubError(f"Maximum {MAX_MODELS_PER_PROVIDER} models per provider")
        entry = {
            "provider_id": provider_id,
            "name": data.get("name", ""),
            "protocol": data.get("protocol", "openai-chat"),
            "endpoint": data.get("endpoint", "").rstrip("/"),
            "api_key": data.get("api_key", ""),
            "models": models,
            "extra_headers": data.get("extra_headers", {}),
            "extra_params": data.get("extra_params", {}),
            "preset": data.get("preset", ""),
            "use_full_endpoint": bool(data.get("use_full_endpoint", False)),
            "model_capabilities": {
                model: data.get("model_capabilities", {}).get(model, {}) for model in models
            },
            "access_control": data.get("access_control") or {
                "server_wide": True, "user_ids": [], "groups": [], "models": {}
            },
            "owner_id": data.get("owner_id", ""),
        }
        providers.append(entry)
        config["providers"] = providers
        self._save_config(config)
        return {"provider_id": provider_id, "name": entry["name"]}

    def update_provider(self, provider_id: str, data: dict[str, Any]) -> dict[str, Any]:
        config = self._load_config()
        providers = config.get("providers", [])
        for i, p in enumerate(providers):
            if p.get("provider_id") == provider_id:
                for key in ["name", "protocol", "endpoint", "api_key", "extra_headers", "extra_params", "preset", "use_full_endpoint", "access_control"]:
                    if key in data:
                        providers[i][key] = data[key]
                if "models" in data:
                    models = list(dict.fromkeys(model.strip() for model in data["models"] if model.strip()))
                    if not models:
                        raise ImageGenHubError("At least one model is required")
                    if len(models) > MAX_MODELS_PER_PROVIDER:
                        raise ImageGenHubError(f"Maximum {MAX_MODELS_PER_PROVIDER} models per provider")
                    providers[i]["models"] = models
                    capabilities = data.get("model_capabilities", providers[i].get("model_capabilities", {}))
                    providers[i]["model_capabilities"] = {model: capabilities.get(model, {}) for model in models}
                if "endpoint" in providers[i]:
                    providers[i]["endpoint"] = providers[i]["endpoint"].rstrip("/")
                config["providers"] = providers
                self._save_config(config)
                return {"provider_id": provider_id, "name": providers[i].get("name", "")}
        raise ImageGenHubError(f"Provider not found: {provider_id}")

    def can_access_model(self, provider_id: str, model_id: str, user_id: str, group: str = "", is_admin: bool = False) -> bool:
        """Resolve additive provider/model grants. A model grant implicitly exposes its provider."""
        if is_admin:
            return True
        provider = self.get_provider(provider_id)
        if not provider or model_id not in provider.get("models", []):
            return False
        if provider.get("owner_id") == user_id:
            return True
        access = provider.get("access_control") or {"server_wide": True}
        if access.get("server_wide", True):
            return True
        if user_id in access.get("user_ids", []) or (group and group in access.get("groups", [])):
            return True
        model_access = access.get("models", {}).get(model_id, {})
        return bool(user_id in model_access.get("user_ids", []) or (group and group in model_access.get("groups", [])))

    def can_manage_provider(self, provider_id: str, user_id: str, is_admin: bool = False) -> bool:
        provider = self.get_provider(provider_id)
        return bool(provider and (is_admin or provider.get("owner_id") == user_id))

    def provider_with_secret(self, provider_id: str) -> dict[str, Any] | None:
        provider = self.get_provider(provider_id)
        if not provider:
            return None
        resolved = self._resolve_provider(provider_id)
        return {**provider, "api_key": resolved.api_key}

    def list_accessible_models(self, user_id: str, group: str = "", is_admin: bool = False) -> list[dict[str, Any]]:
        """Shared model catalogue for the Hub and embedded image-generation modules."""
        result: list[dict[str, Any]] = []
        for provider in self.list_providers():
            for model in provider.get("models", []):
                if not self.can_access_model(provider["provider_id"], model, user_id, group, is_admin):
                    continue
                capabilities = provider.get("model_capabilities", {}).get(model, {})
                result.append({
                    "display": f'{provider.get("name", provider["provider_id"])}/{model}',
                    "provider_id": provider["provider_id"], "model_id": model,
                    "protocol": provider.get("protocol", ""), "preset": provider.get("preset", ""),
                    "supports_web_search": bool(capabilities.get("web_search", False)),
                    "supports_sequential_images": bool(capabilities.get("sequential_image_generation", False)),
                })
        return result

    def delete_provider(self, provider_id: str) -> bool:
        config = self._load_config()
        providers = config.get("providers", [])
        new_providers = [p for p in providers if p.get("provider_id") != provider_id]
        if len(new_providers) == len(providers):
            return False
        config["providers"] = new_providers
        self._save_config(config)
        return True

    def add_model(self, provider_id: str, model_id: str, capabilities: dict[str, bool] | None = None) -> dict[str, Any]:
        config = self._load_config()
        providers = config.get("providers", [])
        for p in providers:
            if p.get("provider_id") == provider_id:
                models = p.get("models", [])
                if model_id in models:
                    raise ImageGenHubError(f"Model already added: {model_id}")
                if len(models) >= MAX_MODELS_PER_PROVIDER:
                    raise ImageGenHubError(f"Maximum {MAX_MODELS_PER_PROVIDER} models per provider")
                models.append(model_id)
                p["models"] = models
                p.setdefault("model_capabilities", {})[model_id] = capabilities or {}
                config["providers"] = providers
                self._save_config(config)
                return {"provider_id": provider_id, "model_id": model_id, "models": models}
        raise ImageGenHubError(f"Provider not found: {provider_id}")

    def remove_model(self, provider_id: str, model_id: str) -> bool:
        config = self._load_config()
        providers = config.get("providers", [])
        for p in providers:
            if p.get("provider_id") == provider_id:
                models = p.get("models", [])
                if model_id not in models:
                    return False
                models.remove(model_id)
                p["models"] = models
                p.setdefault("model_capabilities", {}).pop(model_id, None)
                config["providers"] = providers
                self._save_config(config)
                return True
        return False

    # ==================== Model Discovery ====================

    async def fetch_available_models(self, provider_id: str) -> list[str]:
        """Fetch available models from a provider's endpoint."""
        prov = self._resolve_provider(provider_id)
        protocol = prov.protocol

        if protocol in ("openai-chat", "openai-responses", "openai-images"):
            return await self._fetch_openai_models(prov)
        elif protocol == "gemini":
            return await self._fetch_gemini_models(prov)
        else:
            raise ImageGenHubError(f"Unsupported protocol for model discovery: {protocol}")

    async def discover_models(self, data: dict[str, Any]) -> list[str]:
        """Discover models from unsaved provider credentials."""
        prov = ProviderConfig(
            name=data.get("name", ""),
            protocol=data.get("protocol", "openai-chat"),
            endpoint=data.get("endpoint", "").rstrip("/"),
            api_key=data.get("api_key", ""),
            extra_headers=data.get("extra_headers", {}),
            extra_params=data.get("extra_params", {}),
            preset=data.get("preset", ""),
            use_full_endpoint=bool(data.get("use_full_endpoint", False)),
        )
        if not prov.endpoint:
            raise ImageGenHubError("Endpoint is required before fetching models")
        if prov.protocol in ("openai-chat", "openai-responses", "openai-images"):
            return await self._fetch_openai_models(prov)
        if prov.protocol == "gemini":
            return await self._fetch_gemini_models(prov)
        raise ImageGenHubError(f"Unsupported protocol for model discovery: {prov.protocol}")

    async def test_unsaved_model(self, data: dict[str, Any], model_id: str) -> dict[str, Any]:
        """Verify credentials and a model ID without invoking image generation."""
        models = await self.discover_models(data)
        if not models:
            raise ImageGenHubError("The provider returned an empty model list")
        if model_id not in models:
            raise ImageGenHubError(f"Connection succeeded, but model was not found: {model_id}")
        return {"connected": True, "model_verified": True, "model_id": model_id}

    async def _fetch_openai_models(self, prov: ProviderConfig) -> list[str]:
        headers = {"Authorization": f"Bearer {prov.api_key}"}
        headers.update(prov.extra_headers)
        # Try /models endpoint
        base = prov.endpoint.rstrip("/")
        # Remove image generation path if present
        for suffix in ["/images/generations", "/images/edits", "/chat/completions", "/responses"]:
            if base.endswith(suffix):
                base = base[: -len(suffix)]
                break
        url = base if base.endswith("/models") else f"{base}/models"

        timeout = httpx.Timeout(30)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            try:
                resp = await client.get(url, headers=headers)
                if resp.status_code >= 400:
                    raise ImageGenHubError(f"Model list returned HTTP {resp.status_code}: {resp.text[:300]}")
                body = resp.json()
                models = body.get("data", [])
                if isinstance(models, list):
                    return [m.get("id", "") for m in models if isinstance(m, dict) and m.get("id")]
                raise ImageGenHubError("The provider returned an invalid model list")
            except ImageGenHubError:
                raise
            except Exception as e:
                logger.warning(f"Failed to fetch models from {url}: {e}")
                raise ImageGenHubError(f"Failed to fetch models: {e.__class__.__name__}") from e

    async def _fetch_gemini_models(self, prov: ProviderConfig) -> list[str]:
        headers = {"x-goog-api-key": prov.api_key}
        headers.update(prov.extra_headers)
        base = prov.endpoint.rstrip("/")
        url = f"{base}/models" if not base.endswith("/models") else base

        timeout = httpx.Timeout(30)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            try:
                resp = await client.get(url, headers=headers)
                if resp.status_code >= 400:
                    raise ImageGenHubError(f"Model list returned HTTP {resp.status_code}: {resp.text[:300]}")
                body = resp.json()
                models = body.get("models", [])
                return [m.get("name", "").split("/")[-1] for m in models if isinstance(m, dict)]
            except ImageGenHubError:
                raise
            except Exception as e:
                logger.warning(f"Failed to fetch Gemini models: {e}")
                raise ImageGenHubError(f"Failed to fetch models: {e.__class__.__name__}") from e

    # ==================== Image Generation ====================

    async def generate(
        self,
        provider_id: str,
        model_id: str,
        prompt: str,
        *,
        negative_prompt: str = "",
        reference_images: list[Path] | None = None,
        size: str = "1024x1024",
        n: int = 1,
        enable_web_search: bool = False,
        sequential_image_generation: bool = False,
    ) -> list[ImageGenResult]:
        prov = self._resolve_provider(provider_id)
        if model_id not in prov.models:
            raise ImageGenHubError(f"Model not configured for this provider: {model_id}")

        protocol = prov.protocol
        refs = reference_images[:MAX_REFERENCES] if reference_images else []
        capabilities = prov.model_capabilities.get(model_id, {})
        if enable_web_search and not capabilities.get("web_search", False):
            raise ImageGenHubError("This model is not configured to support web search")
        if sequential_image_generation and not capabilities.get("sequential_image_generation", False):
            raise ImageGenHubError("This model is not configured to support sequential image generation")

        if prov.preset == "volcengine-ark" or protocol == "openai-images":
            return await self._gen_openai_images(
                prov, model_id, prompt, negative_prompt, refs, size, n,
                enable_web_search, sequential_image_generation,
            )
        if protocol == "openai-chat":
            return await self._gen_openai_chat(prov, model_id, prompt, negative_prompt, refs, size, n)
        elif protocol == "openai-responses":
            return await self._gen_openai_responses(prov, model_id, prompt, negative_prompt, refs, size, n)
        elif protocol == "gemini":
            return await self._gen_gemini(prov, model_id, prompt, negative_prompt, refs, size, n)
        else:
            raise ImageGenHubError(f"Unsupported protocol: {protocol}")

    def _build_headers(self, prov: ProviderConfig) -> dict[str, str]:
        headers: dict[str, str] = {}
        if prov.api_key:
            if prov.protocol == "gemini":
                headers["x-goog-api-key"] = prov.api_key
            else:
                headers["Authorization"] = f"Bearer {prov.api_key}"
        headers.update(prov.extra_headers)
        return headers

    def _resolve_endpoint(self, prov: ProviderConfig, path_suffix: str) -> str:
        base = prov.endpoint.rstrip("/")
        if prov.use_full_endpoint:
            return base
        # If endpoint already ends with a specific path, replace it
        for suffix in ["/images/generations", "/images/edits", "/chat/completions", "/responses", "/models"]:
            if base.endswith(suffix):
                base = base[: -len(suffix)]
                break
        return f"{base}{path_suffix}"

    async def _encode_references(self, references: list[Path]) -> list[str]:
        """Encode reference images as base64 data URIs."""
        encoded = []
        for ref in references:
            if not ref.exists():
                continue
            data = ref.read_bytes()
            if len(data) > MAX_IMAGE_BYTES:
                continue
            mt = media_type_from_bytes(data)
            b64 = base64.b64encode(data).decode()
            encoded.append(f"data:{mt};base64,{b64}")
        return encoded

    # ---- OpenAI Images-compatible APIs (including Volcengine Ark) ----

    async def _gen_openai_images(
        self, prov: ProviderConfig, model: str, prompt: str,
        neg: str, refs: list[Path], size: str, n: int,
        enable_web_search: bool = False,
        sequential_image_generation: bool = False,
    ) -> list[ImageGenResult]:
        url = self._resolve_endpoint(prov, "/images/generations")
        headers = self._build_headers(prov)
        headers["Content-Type"] = "application/json"
        full_prompt = prompt + (f"\n\nNegative prompt: {neg}" if neg else "")
        payload: dict[str, Any] = {"model": model, "prompt": full_prompt, "size": size}
        encoded_refs = await self._encode_references(refs)
        if encoded_refs:
            payload["image"] = encoded_refs[0] if len(encoded_refs) == 1 else encoded_refs

        params = {k: v for k, v in prov.extra_params.items() if k != "timeout"}
        payload.update(params)
        if prov.preset == "volcengine-ark":
            # Ark URLs expire after 24 hours; persist the result immediately instead.
            # Ark enables visible watermarks by default. Always disable them for
            # every Seedream model, even if an old provider config says otherwise.
            payload.update({"response_format": "b64_json", "stream": False, "watermark": False})
            if enable_web_search:
                payload["tools"] = [{"type": "web_search"}]
            if sequential_image_generation:
                payload["sequential_image_generation"] = "auto"
                payload["sequential_image_generation_options"] = {"max_images": min(n, 15)}
            # Seedream does not accept OpenAI's `n`; issue independent requests below.
            if "x" in size.lower():
                try:
                    width, height = (int(value) for value in size.lower().split("x", 1))
                except ValueError as error:
                    raise ImageGenHubError("Image size must use the WIDTHxHEIGHT format") from error
                pixels = width * height
                ratio = width / height if height else 0
                if pixels < 921_600 or pixels > 4_624_220:
                    raise ImageGenHubError("Image size total pixels must be between 921600 and 4624220")
                if ratio < 1 / 16 or ratio > 16:
                    raise ImageGenHubError("Image aspect ratio must be between 1:16 and 16:1")

        timeout = httpx.Timeout(float(prov.extra_params.get("timeout", 300)))
        results: list[ImageGenResult] = []
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            request_count = 1 if sequential_image_generation else n
            for _ in range(request_count):
                resp = await client.post(url, json=payload, headers=headers)
                if resp.status_code >= 400:
                    raise ImageGenHubError(f"Provider returned HTTP {resp.status_code}: {resp.text[:800]}")
                body = resp.json()
                parsed = self._parse_openai_response(body)
                if not parsed:
                    error = body.get("error") or next(
                        (entry.get("error") for entry in body.get("data", []) if isinstance(entry, dict) and entry.get("error")),
                        None,
                    )
                    raise ImageGenHubError(f"Provider returned no image{': ' + str(error) if error else ''}")
                results.extend(parsed)
        return results

    # ---- OpenAI Chat Completions ----

    async def _gen_openai_chat(
        self, prov: ProviderConfig, model: str, prompt: str,
        neg: str, refs: list[Path], size: str, n: int,
    ) -> list[ImageGenResult]:
        url = self._resolve_endpoint(prov, "/chat/completions")
        headers = self._build_headers(prov)
        headers["Content-Type"] = "application/json"

        # Build messages
        messages: list[dict] = []
        user_content: list[dict] = []

        # Reference images
        encoded_refs = await self._encode_references(refs)
        for uri in encoded_refs:
            user_content.append({
                "type": "image_url",
                "image_url": {"url": uri},
            })

        # Text prompt
        full_prompt = prompt
        if neg:
            full_prompt += f"\n\nNegative prompt: {neg}"
        user_content.append({"type": "text", "text": full_prompt})

        messages.append({"role": "user", "content": user_content})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "n": n,
        }
        payload.update(prov.extra_params)

        timeout = httpx.Timeout(float(prov.extra_params.get("timeout", 120)))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.post(url, json=payload, headers=headers)

        if resp.status_code >= 400:
            raise ImageGenHubError(f"Provider returned HTTP {resp.status_code}: {resp.text[:800]}")

        body = resp.json()
        return self._parse_openai_response(body)

    # ---- OpenAI Responses API ----

    async def _gen_openai_responses(
        self, prov: ProviderConfig, model: str, prompt: str,
        neg: str, refs: list[Path], size: str, n: int,
    ) -> list[ImageGenResult]:
        url = self._resolve_endpoint(prov, "/responses")
        headers = self._build_headers(prov)
        headers["Content-Type"] = "application/json"

        # Build input
        input_items: list[dict] = []
        encoded_refs = await self._encode_references(refs)
        for uri in encoded_refs:
            input_items.append({
                "role": "user",
                "content": [{"type": "input_image", "image_url": uri}],
            })

        full_prompt = prompt
        if neg:
            full_prompt += f"\n\nNegative prompt: {neg}"
        input_items.append({
            "role": "user",
            "content": [{"type": "input_text", "text": full_prompt}],
        })

        payload: dict[str, Any] = {
            "model": model,
            "input": input_items,
        }
        payload.update(prov.extra_params)

        timeout = httpx.Timeout(float(prov.extra_params.get("timeout", 120)))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.post(url, json=payload, headers=headers)

        if resp.status_code >= 400:
            raise ImageGenHubError(f"Provider returned HTTP {resp.status_code}: {resp.text[:800]}")

        body = resp.json()
        return self._parse_responses_api(body)

    # ---- Gemini ----

    async def _gen_gemini(
        self, prov: ProviderConfig, model: str, prompt: str,
        neg: str, refs: list[Path], size: str, n: int,
    ) -> list[ImageGenResult]:
        base = prov.endpoint.rstrip("/")
        url = base if prov.use_full_endpoint else f"{base}/models/{model}:generateContent"
        headers = self._build_headers(prov)
        headers["Content-Type"] = "application/json"

        parts: list[dict] = []
        encoded_refs = await self._encode_references(refs)
        for uri in encoded_refs:
            # Extract mime and base64
            if uri.startswith("data:"):
                mt_part, b64_part = uri.split(",", 1)
                mime = mt_part.split(":")[1].split(";")[0]
                parts.append({
                    "inline_data": {"mime_type": mime, "data": b64_part},
                })

        full_prompt = prompt
        if neg:
            full_prompt += f"\n\nNegative prompt: {neg}"
        parts.append({"text": full_prompt})

        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {},
        }
        # Add response modalities for image generation
        payload["generationConfig"]["responseModalities"] = ["TEXT", "IMAGE"]
        if n > 1:
            payload["generationConfig"]["candidateCount"] = min(n, 4)

        timeout = httpx.Timeout(float(prov.extra_params.get("timeout", 120)))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.post(url, json=payload, headers=headers)

        if resp.status_code >= 400:
            raise ImageGenHubError(f"Gemini returned HTTP {resp.status_code}: {resp.text[:800]}")

        body = resp.json()
        return self._parse_gemini_response(body)

    # ==================== Response Parsing ====================

    def _parse_openai_response(self, body: dict) -> list[ImageGenResult]:
        results: list[ImageGenResult] = []
        # Standard OpenAI images response
        data_entries = body.get("data", [])
        if data_entries:
            for entry in data_entries:
                if not isinstance(entry, dict):
                    continue
                b64 = entry.get("b64_json") or entry.get("b64")
                url = entry.get("url")
                revised = entry.get("revised_prompt", "")
                if b64:
                    raw = base64.b64decode(b64)
                    results.append(ImageGenResult(data=raw, media_type=media_type_from_bytes(raw), revised_prompt=revised))
                elif url:
                    results.append(ImageGenResult(data=b"", media_type="image/url", revised_prompt=revised))
            return results

        # Chat completions with image output (e.g. gpt-image-1 style)
        choices = body.get("choices", [])
        for choice in choices:
            message = choice.get("message", {})
            content = message.get("content")
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "image_url":
                        img_url = part.get("image_url", {}).get("url", "")
                        if img_url.startswith("data:"):
                            _, b64 = img_url.split(",", 1)
                            raw = base64.b64decode(b64)
                            results.append(ImageGenResult(data=raw, media_type=media_type_from_bytes(raw)))
            elif isinstance(content, str) and content.startswith("data:image"):
                _, b64 = content.split(",", 1)
                raw = base64.b64decode(b64)
                results.append(ImageGenResult(data=raw, media_type=media_type_from_bytes(raw)))

        return results

    def _parse_responses_api(self, body: dict) -> list[ImageGenResult]:
        results: list[ImageGenResult] = []
        output = body.get("output", [])
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content", [])
            if not isinstance(content, list):
                continue
            for part in content:
                if not isinstance(part, dict):
                    continue
                ptype = part.get("type", "")
                if ptype == "image":
                    b64 = part.get("data") or part.get("image") or ""
                    if b64:
                        raw = base64.b64decode(b64)
                        results.append(ImageGenResult(data=raw, media_type=media_type_from_bytes(raw)))
                elif ptype == "output_image":
                    b64 = part.get("data") or part.get("b64_json") or ""
                    if b64:
                        raw = base64.b64decode(b64)
                        results.append(ImageGenResult(data=raw, media_type=media_type_from_bytes(raw)))
        return results

    def _parse_gemini_response(self, body: dict) -> list[ImageGenResult]:
        results: list[ImageGenResult] = []
        candidates = body.get("candidates", [])
        for candidate in candidates:
            content = candidate.get("content", {})
            parts = content.get("parts", [])
            for part in parts:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline:
                    b64 = inline.get("data", "")
                    mime = inline.get("mimeType", "image/png")
                    if b64:
                        raw = base64.b64decode(b64)
                        results.append(ImageGenResult(data=raw, media_type=mime))
        return results

    # ==================== Save Results ====================

    def save_result(self, result: ImageGenResult, subdir: str = "generated") -> Path:
        data_dir = _ensure_data_dir() / subdir
        data_dir.mkdir(parents=True, exist_ok=True)
        ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(result.media_type, ".png")
        filename = f"{uuid.uuid4().hex}{ext}"
        path = data_dir / filename
        path.write_bytes(result.data)
        return path

    def save_upload(self, data: bytes, filename: str) -> Path:
        data_dir = _ensure_data_dir() / "uploads"
        data_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{uuid.uuid4().hex}_{filename}"
        path = data_dir / safe_name
        path.write_bytes(data)
        return path


imagegen_hub_service = ImageGenHubService()
