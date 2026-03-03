import asyncio

from app.core.config import Settings
from app.services import llm_service as llm_module


def test_llm_service_falls_back_when_openai_client_init_fails(monkeypatch):
    class BrokenAsyncOpenAI:
        def __init__(self, *args, **kwargs):
            raise TypeError("AsyncClient.__init__() got an unexpected keyword argument 'proxies'")

    monkeypatch.setattr(llm_module, "AsyncOpenAI", BrokenAsyncOpenAI)
    monkeypatch.setattr(
        llm_module,
        "get_settings",
        lambda: Settings(_env_file=None, LLM_PROVIDER="openai", OPENAI_API_KEY="test-key"),
    )

    service = llm_module.LLMService()
    result = asyncio.run(service.assist_idea("Levis mens hoodies", []))

    assert service.client is None
    assert service.provider == "disabled"
    assert result["provider"] == "fallback"
    assert result["formatted_product_idea"] == "Levis mens hoodies"
