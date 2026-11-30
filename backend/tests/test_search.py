from datetime import datetime, timedelta, timezone

from backend.tools import _relevant_results, news_search, web_search


def test_situation_query_keeps_results_matching_its_country():
    result = {
        "title": "India country overview",
        "url": "https://example.com/india",
        "snippet": "An overview of India.",
    }

    assert _relevant_results("India Situation", [result]) == [result]


def test_web_search_returns_relevant_bing_results_when_duckduckgo_is_empty(monkeypatch):
    result = {
        "title": "India country overview",
        "url": "https://example.com/india",
        "snippet": "An overview of India.",
    }
    monkeypatch.setattr("backend.tools.duckduckgo_search", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("backend.tools._bing_web_search", lambda *_args, **_kwargs: [result])
    monkeypatch.setattr("backend.tools._wikipedia_search", lambda *_args, **_kwargs: [])

    assert web_search("India Situation") == [result]


def test_situation_news_searches_recent_results_for_the_country(monkeypatch):
    queries = []
    now = datetime.now(timezone.utc)
    article = {
        "title": "India: latest developments",
        "url": "https://example.com/news/india",
        "site": "Example News",
        "snippet": "Recent developments across India.",
        "publishedAt": now.isoformat(),
    }
    stale_article = {
        **article,
        "title": "Old India report",
        "url": "https://example.com/news/old-india",
        "publishedAt": (now - timedelta(days=8)).isoformat(),
    }
    monkeypatch.setattr(
        "backend.tools._google_news_search",
        lambda query, *_args: queries.append(query) or [article, stale_article],
    )
    monkeypatch.setattr("backend.tools._bing_news_search", lambda query, *_args: queries.append(query) or [])

    results = news_search("India Situation")

    assert queries and all(query == "India when:7d" for query in queries)
    assert [item["url"] for item in results] == [article["url"]]
