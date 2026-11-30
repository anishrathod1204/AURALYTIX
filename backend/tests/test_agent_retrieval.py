import asyncio

import pytest

from backend.agent import AuralytixAgent


@pytest.mark.parametrize("tools", [
    ["web", "wikipedia"],
    ["weather"],
    ["news"],
    ["video"],
])
def test_queries_include_web_and_youtube_results(monkeypatch, tools):
    web_result = {
        "title": "Solar energy overview",
        "url": "https://example.com/solar",
        "site": "example.com",
        "snippet": "Solar energy comes from sunlight.",
    }
    video_result = {
        "video_id": "abcdefghijk",
        "title": "Solar energy explained",
        "channel": "Example",
        "url": "https://www.youtube.com/watch?v=abcdefghijk",
    }
    calls = []
    answer_evidence = []

    class Memory:
        def retrieve(self, *_args):
            return []

        def add(self, *_args):
            return None

    agent = AuralytixAgent()
    agent._memory = Memory()
    monkeypatch.setattr("backend.agent.get_history", lambda *_args: [])
    monkeypatch.setattr("backend.agent.classify_intent", lambda *_args: {
        "intent": "general_knowledge" if "web" in tools else tools[0],
        "tools": tools,
        "entities": {},
        "time_range": "",
    })
    monkeypatch.setattr("backend.agent.github_repo_target", lambda *_args: None)
    monkeypatch.setattr("backend.agent.web_search", lambda query: calls.append(("web", query)) or [web_result])
    monkeypatch.setattr("backend.agent.youtube_search", lambda query: calls.append(("youtube", query)) or [video_result])
    monkeypatch.setattr("backend.agent.news_search", lambda *_args: [])
    monkeypatch.setattr("backend.agent.weather_info", lambda *_args: {"error": "Weather provider unavailable."})
    monkeypatch.setattr("backend.agent.synthesize_answer", lambda _query, sources, _history: answer_evidence.extend(sources) or "A source-backed answer.")
    monkeypatch.setattr("backend.agent.append_exchange", lambda *_args: None)
    monkeypatch.setattr("backend.agent.save_query_history", lambda *_args: None)

    result = asyncio.run(agent.run("Explain solar energy", "test-session"))

    assert calls == [("web", "Explain solar energy"), ("youtube", "Explain solar energy")]
    assert result["dashboard_data"]["retrieval"]["web"] == "available"
    assert result["dashboard_data"]["retrieval"]["videos"] == "available"
    assert any(source["type"] == "Web" for source in result["sources"])
    assert any(source["type"] == "Video" for source in result["sources"])
    assert result["dashboard_data"]["videos"] == [video_result]
    assert all(source["type"] != "Video" for source in answer_evidence)


def test_city_first_weather_query_uses_extracted_location(monkeypatch):
    calls = []

    class Memory:
        def retrieve(self, *_args):
            return []

        def add(self, *_args):
            return None

    agent = AuralytixAgent()
    agent._memory = Memory()
    monkeypatch.setattr("backend.agent.get_history", lambda *_args: [])
    monkeypatch.setattr("backend.agent.github_repo_target", lambda *_args: None)
    monkeypatch.setattr("backend.agent.web_search", lambda *_args: [])
    monkeypatch.setattr("backend.agent.youtube_search", lambda *_args: [])
    monkeypatch.setattr("backend.agent.weather_info", lambda city: calls.append(city) or {
        "city": city,
        "temperature": 26,
        "condition": "Clear sky",
    })
    monkeypatch.setattr("backend.agent.synthesize_answer", lambda *_args: "Current conditions are clear.")
    monkeypatch.setattr("backend.agent.append_exchange", lambda *_args: None)
    monkeypatch.setattr("backend.agent.save_query_history", lambda *_args: None)

    result = asyncio.run(agent.run("pune weather", "test-session"))

    assert calls == ["pune"]
    assert result["dashboard_data"]["weather"]["city"] == "pune"


def test_situation_query_combines_news_and_web_sources(monkeypatch):
    calls = []

    class Memory:
        def retrieve(self, *_args):
            return []

        def add(self, *_args):
            return None

    agent = AuralytixAgent()
    agent._memory = Memory()
    monkeypatch.setattr("backend.agent.get_history", lambda *_args: [])
    monkeypatch.setattr("backend.agent.github_repo_target", lambda *_args: None)
    monkeypatch.setattr("backend.agent.web_search", lambda query: calls.append(("web", query)) or [{
        "title": "India overview",
        "url": "https://example.com/india",
        "site": "Example",
        "snippet": "Background information about India.",
    }])
    monkeypatch.setattr("backend.agent.news_search", lambda query: calls.append(("news", query)) or [{
        "title": "Recent developments in India",
        "url": "https://example.com/news/india",
        "source": "Example News",
        "description": "A recent report about India.",
        "publishedAt": "2026-11-30T10:00:00Z",
    }])
    monkeypatch.setattr("backend.agent.youtube_search", lambda *_args: [])
    monkeypatch.setattr("backend.agent.synthesize_answer", lambda *_args: "A brief grounded in current and background sources.")
    monkeypatch.setattr("backend.agent.append_exchange", lambda *_args: None)
    monkeypatch.setattr("backend.agent.save_query_history", lambda *_args: None)

    result = asyncio.run(agent.run("India Situation", "test-session"))

    assert calls == [("web", "India Situation"), ("news", "India Situation")]
    assert {source["type"] for source in result["sources"]} == {"Web", "News"}
    assert result["dashboard_data"]["retrieval"]["web"] == "available"
    assert result["dashboard_data"]["retrieval"]["news"] == "available"
