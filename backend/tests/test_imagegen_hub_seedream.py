from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.services.imagegen_hub_service import ImageGenHubError, ImageGenHubService, ProviderConfig


@pytest.mark.asyncio
async def test_seedream_preset_uses_ark_images_payload_and_repeats_count(tmp_path: Path) -> None:
    service = ImageGenHubService()
    reference = tmp_path / "reference.png"
    reference.write_bytes(b"\x89PNG\r\n\x1a\nreference")
    provider = ProviderConfig(
        protocol="openai-images",
        preset="volcengine-ark",
        endpoint="https://ark.cn-beijing.volces.com/api/v3",
        api_key="secret",
        extra_params={"watermark": False, "timeout": 12},
    )
    response = httpx.Response(
        200,
        json={"data": [{"b64_json": "iVBORw0KGgpyZXN1bHQ="}]},
        request=httpx.Request("POST", "https://ark.cn-beijing.volces.com/api/v3/images/generations"),
    )

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=response)) as post:
        results = await service._gen_openai_images(
            provider, "seedream-model-id", "draw", "noise", [reference], "1024x1024", 2,
        )

    assert len(results) == 2
    assert post.await_count == 2
    request = post.await_args_list[0]
    assert request.args[0] == "https://ark.cn-beijing.volces.com/api/v3/images/generations"
    assert request.kwargs["headers"]["Authorization"] == "Bearer secret"
    assert request.kwargs["json"] == {
        "model": "seedream-model-id",
        "prompt": "draw\n\nNegative prompt: noise",
        "size": "1024x1024",
        "image": "data:image/png;base64,iVBORw0KGgpyZWZlcmVuY2U=",
        "watermark": False,
        "response_format": "b64_json",
        "stream": False,
    }


@pytest.mark.asyncio
async def test_seedream_preset_forces_watermark_off() -> None:
    service = ImageGenHubService()
    provider = ProviderConfig(
        protocol="openai-images",
        preset="volcengine-ark",
        endpoint="https://ark.cn-beijing.volces.com/api/v3",
        api_key="secret",
        extra_params={"watermark": True},
    )
    response = httpx.Response(
        200,
        json={"data": [{"b64_json": "aW1hZ2U="}]},
        request=httpx.Request("POST", "https://ark.cn-beijing.volces.com/api/v3/images/generations"),
    )
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=response)) as post:
        await service._gen_openai_images(provider, "seedream", "draw", "", [], "2048x2048", 1)

    assert post.await_args.kwargs["json"]["watermark"] is False


@pytest.mark.asyncio
async def test_seedream_rejects_exact_resolution_outside_pixel_range() -> None:
    service = ImageGenHubService()
    provider = ProviderConfig(protocol="openai-images", preset="volcengine-ark", endpoint="https://ark.cn-beijing.volces.com/api/v3", api_key="secret")

    with pytest.raises(ImageGenHubError, match="total pixels"):
        await service._gen_openai_images(provider, "seedream", "draw", "", [], "512x512", 1)


def test_provider_preset_is_persisted_and_exposed() -> None:
    service = ImageGenHubService()
    config: dict = {}
    service._load_config = lambda: config  # type: ignore[method-assign]
    service._save_config = lambda value: config.update(value) or []  # type: ignore[method-assign]

    created = service.add_provider({
        "name": "火山引擎（方舟）",
        "protocol": "openai-images",
        "endpoint": "https://ark.cn-beijing.volces.com/api/v3",
        "api_key": "secret",
        "preset": "volcengine-ark",
        "models": ["seedream-model-id"],
        "use_full_endpoint": True,
        "model_capabilities": {"seedream-model-id": {"web_search": True, "sequential_image_generation": True}},
    })

    provider = service.get_provider(created["provider_id"])
    assert provider is not None
    assert provider["preset"] == "volcengine-ark"
    assert provider["has_api_key"] is True
    assert provider["models"] == ["seedream-model-id"]
    assert provider["use_full_endpoint"] is True
    assert provider["model_capabilities"]["seedream-model-id"]["web_search"] is True


def test_model_access_grant_implicitly_exposes_restricted_provider() -> None:
    service = ImageGenHubService()
    service.get_provider = lambda _provider_id: {
        "models": ["public-model", "private-model"],
        "access_control": {
            "server_wide": False,
            "user_ids": [],
            "groups": [],
            "models": {"private-model": {"user_ids": ["user-1"], "groups": []}},
        },
    }  # type: ignore[method-assign]

    assert service.can_access_model("provider", "private-model", "user-1") is True
    assert service.can_access_model("provider", "public-model", "user-1") is False
    assert service.can_access_model("provider", "public-model", "admin", is_admin=True) is True


def test_provider_owner_can_manage_and_use_private_models() -> None:
    service = ImageGenHubService()
    service.get_provider = lambda _provider_id: {
        "owner_id": "owner-1",
        "models": ["private-model"],
        "access_control": {"server_wide": False, "user_ids": [], "groups": [], "models": {}},
    }  # type: ignore[method-assign]

    assert service.can_manage_provider("provider", "owner-1") is True
    assert service.can_access_model("provider", "private-model", "owner-1") is True
    assert service.can_manage_provider("provider", "other-user") is False
    assert service.can_manage_provider("provider", "admin", is_admin=True) is True


def test_provider_requires_at_least_one_model() -> None:
    service = ImageGenHubService()
    service._load_config = lambda: {}  # type: ignore[method-assign]
    with pytest.raises(Exception, match="At least one model"):
        service.add_provider({"name": "empty", "endpoint": "https://example.com/v1", "models": []})


@pytest.mark.asyncio
async def test_discover_models_uses_unsaved_provider_credentials() -> None:
    service = ImageGenHubService()
    with patch.object(service, "_fetch_openai_models", new=AsyncMock(return_value=["model-a", "model-b"])) as fetch:
        models = await service.discover_models({
            "protocol": "openai-images",
            "endpoint": "https://example.com/v1/",
            "api_key": "secret",
            "preset": "volcengine-ark",
        })
    assert models == ["model-a", "model-b"]
    provider = fetch.await_args.args[0]
    assert provider.endpoint == "https://example.com/v1"
    assert provider.api_key == "secret"


def test_full_endpoint_is_used_verbatim() -> None:
    service = ImageGenHubService()
    provider = ProviderConfig(
        endpoint="https://provider.example/custom/generate",
        use_full_endpoint=True,
    )
    assert service._resolve_endpoint(provider, "/images/generations") == "https://provider.example/custom/generate"


@pytest.mark.asyncio
async def test_seedream_optional_features_are_added_to_payload() -> None:
    service = ImageGenHubService()
    provider = ProviderConfig(
        protocol="openai-images",
        preset="volcengine-ark",
        endpoint="https://ark.cn-beijing.volces.com/api/v3",
        api_key="secret",
    )
    response = httpx.Response(
        200,
        json={"data": [{"b64_json": "iVBORw0KGgpyZXN1bHQ="}]},
        request=httpx.Request("POST", "https://ark.cn-beijing.volces.com/api/v3/images/generations"),
    )
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=response)) as post:
        await service._gen_openai_images(
            provider, "seedream-lite", "draw", "", [], "2K", 8, True, True,
        )
    assert post.await_count == 1
    payload = post.await_args.kwargs["json"]
    assert payload["tools"] == [{"type": "web_search"}]
    assert payload["sequential_image_generation"] == "auto"
    assert payload["sequential_image_generation_options"] == {"max_images": 8}


@pytest.mark.asyncio
async def test_unsaved_model_connection_test_verifies_model_without_generation() -> None:
    service = ImageGenHubService()
    with patch.object(service, "discover_models", new=AsyncMock(return_value=["model-a", "model-b"])) as discover:
        result = await service.test_unsaved_model(
            {"protocol": "openai-images", "endpoint": "https://example.com/v1", "api_key": "secret"},
            "model-b",
        )
    assert result == {"connected": True, "model_verified": True, "model_id": "model-b"}
    discover.assert_awaited_once()
