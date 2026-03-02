from app.core.config import Settings


def test_discovery_providers_prioritize_serpapi_when_configured():
    settings = Settings(
        DISCOVERY_SEARCH_PROVIDERS="duckduckgo,rapidapi",
        SERPAPI_API_KEY="test-key",
    )

    assert settings.discovery_providers == ["serpapi", "duckduckgo", "rapidapi"]
