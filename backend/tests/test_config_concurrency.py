from app.api.config import ModelConnectionTestRequest


def test_router_model_refresh_does_not_require_form_endpoint() -> None:
    request = ModelConnectionTestRequest(mode="9router", protocol="openai-chat", endpoint="")

    assert request.endpoint == ""
    assert request.models == {}
