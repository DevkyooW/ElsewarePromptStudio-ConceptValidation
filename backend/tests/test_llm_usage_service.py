from app.services.llm_usage_service import LlmUsageService


def test_usage_summary_is_isolated_by_account(tmp_path):
    service = LlmUsageService(str(tmp_path))
    service.record("user-a", "model-one", 100, 20)
    service.record("user-a", "model-two", 50, 10)
    service.record("user-b", "private-model", 999, 999)

    summary = service.summary("user-a", "total")

    assert summary["calls"] == 2
    assert summary["input_tokens"] == 150
    assert summary["output_tokens"] == 30
    assert {item["model"] for item in summary["models"]} == {"model-one", "model-two"}
    assert "private-model" not in {item["model"] for item in summary["models"]}
