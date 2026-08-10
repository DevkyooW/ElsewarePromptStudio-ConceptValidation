import pytest
from fastapi import HTTPException

from app.api.config import ModelConnectionTestRequest, _effective_endpoint


def test_router_model_refresh_does_not_require_form_endpoint() -> None:
    request = ModelConnectionTestRequest(mode="9router", protocol="openai-chat", endpoint="")

    assert request.endpoint == ""
    assert request.models == {}


def test_router_model_refresh_uses_server_endpoint(monkeypatch) -> None:
    monkeypatch.setenv("ROUTER_ENDPOINT", "http://9router:20128/v1")
    request = ModelConnectionTestRequest(mode="9router", endpoint="")

    assert _effective_endpoint(request) == "http://9router:20128/v1"


def test_custom_provider_never_falls_back_to_managed_router(monkeypatch) -> None:
    monkeypatch.setenv("ROUTER_ENDPOINT", "http://9router:20128/v1")
    request = ModelConnectionTestRequest(mode="custom", endpoint="")

    with pytest.raises(HTTPException) as error:
        _effective_endpoint(request)
    assert error.value.status_code == 422
