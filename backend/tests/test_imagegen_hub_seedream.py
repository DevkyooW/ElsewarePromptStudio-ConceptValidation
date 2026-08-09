from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.services.imagegen_hub_service import ImageGenHubService, ProviderConfig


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
            provider, "seedream-model-id", "draw", "noise", [reference], "512x512", 2,
        )

    assert len(results) == 2
    assert post.await_count == 2
    request = post.await_args_list[0]
    assert request.args[0] == "https://ark.cn-beijing.volces.com/api/v3/images/generations"
    assert request.kwargs["headers"]["Authorization"] == "Bearer secret"
    assert request.kwargs["json"] == {
        "model": "seedream-model-id",
        "prompt": "draw\n\nNegative prompt: noise",
        "size": "2K",
        "image": "data:image/png;base64,iVBORw0KGgpyZWZlcmVuY2U=",
        "watermark": False,
        "response_format": "b64_json",
        "stream": False,
    }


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
    })

    provider = service.get_provider(created["provider_id"])
    assert provider is not None
    assert provider["preset"] == "volcengine-ark"
    assert provider["has_api_key"] is True
    assert provider["models"] == ["seedream-model-id"]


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
