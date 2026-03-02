import asyncio

from app.connectors.search.duckduckgo_provider import DuckDuckGoSearchProvider
from app.connectors.social.reddit_api import RedditApiConnector
from app.core.config import Settings


def test_reddit_health_reports_search_fallback_without_oauth():
    connector = RedditApiConnector()
    connector.settings = Settings(_env_file=None, REDDIT_CLIENT_ID="", REDDIT_CLIENT_SECRET="")

    health = asyncio.run(connector.health())

    assert health["configured"] is True
    assert health["oauth_configured"] is False
    assert health["mode"] == "public_json_fallback"


def test_reddit_search_uses_public_json_without_oauth(monkeypatch):
    async def fake_public(self, query: str, limit: int = 25, sort: str = "relevance"):
        assert query == "coffee"
        assert limit == 1
        assert sort == "relevance"
        return [
            {
                "social_id": "reddit:abc123",
                "source": "reddit",
                "source_label": "Reddit (public)",
                "source_variant": "public",
                "title": "Coffee public result",
                "text": "Pulled directly from Reddit public JSON.",
                "thumbnail_url": None,
                "image_url": None,
                "author": "beanfan",
                "permalink": "https://reddit.com/r/coffee/comments/abc123/public_result",
                "created_at": None,
                "engagement": {
                    "likes": 11,
                    "comments": 3,
                    "shares": 1,
                    "views": 0,
                },
            }
        ]

    async def fail_fallback(self, query: str, limit: int):
        raise AssertionError("search fallback should not run when public JSON succeeds")

    monkeypatch.setattr(RedditApiConnector, "_search_public_json", fake_public)
    monkeypatch.setattr(RedditApiConnector, "_search_fallback", fail_fallback)

    connector = RedditApiConnector()
    connector.settings = Settings(_env_file=None, REDDIT_CLIENT_ID="", REDDIT_CLIENT_SECRET="")

    items = asyncio.run(connector.search("coffee", limit=1))

    assert len(items) == 1
    assert items[0]["title"] == "Coffee public result"
    assert items[0]["source_label"] == "Reddit (public)"
    assert items[0]["source_variant"] == "public"
    assert items[0]["engagement"]["shares"] == 1


def test_reddit_search_falls_back_to_web_results(monkeypatch):
    queries = []

    async def fail_public_json(self, query: str, limit: int = 25, sort: str = "relevance"):
        raise RuntimeError("public JSON unavailable")

    async def fake_search(self, query: str, max_results: int = 20):
        queries.append(query)
        assert max_results == 10
        if query == "site:reddit.com/r coffee":
            return [
                {
                    "title": "Best beans this week",
                    "url": "https://www.reddit.com/r/coffee/comments/abc123/best_beans/?utm_source=test",
                    "snippet": "A roundup of popular beans.",
                },
                {
                    "title": "ignore",
                    "url": "https://example.com/not-reddit",
                    "snippet": "Not a Reddit result.",
                },
                {
                    "title": "duplicate",
                    "url": "https://reddit.com/r/coffee/comments/abc123/best_beans",
                    "snippet": "Duplicate canonical URL.",
                },
            ]
        return [
            {
                "title": "Second query result",
                "url": "https://www.reddit.com/r/snacks/comments/def456/pringles_vs_lays",
                "snippet": "Comparison thread.",
            },
        ]

    monkeypatch.setattr(DuckDuckGoSearchProvider, "search", fake_search)
    monkeypatch.setattr(RedditApiConnector, "_search_public_json", fail_public_json)

    connector = RedditApiConnector()
    connector.settings = Settings(_env_file=None, REDDIT_CLIENT_ID="", REDDIT_CLIENT_SECRET="")

    items = asyncio.run(connector.search("coffee", limit=5))

    assert queries == ["site:reddit.com/r coffee", "site:reddit.com coffee"]
    assert len(items) == 2
    assert items[0]["title"] == "Best beans this week"
    assert items[0]["permalink"] == "https://reddit.com/r/coffee/comments/abc123/best_beans"
    assert items[0]["social_id"] == "reddit:web:r:coffee:comments:abc123:best_beans"
    assert items[0]["source_label"] == "Reddit (web)"
    assert items[0]["source_variant"] == "web"
    assert items[0]["engagement"]["likes"] == 0
    assert items[1]["permalink"] == "https://reddit.com/r/snacks/comments/def456/pringles_vs_lays"
