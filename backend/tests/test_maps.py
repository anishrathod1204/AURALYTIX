import requests

from backend.maps import build_map_data


def test_map_events_must_match_a_retrieved_source(monkeypatch):
    source_url = "https://example.com/news/paris-protests"
    monkeypatch.setattr(
        "backend.maps.local_ollama_json",
        lambda *_args: {
            "events": [{
                "place": "Paris",
                "category": "protests/unrest",
                "severity": "medium",
                "headline": "Protests in Paris as debate continues",
                "source_url": source_url,
            }, {
                "place": "London",
                "category": "politics",
                "severity": "low",
                "headline": "Invented event",
                "source_url": "https://example.com/not-retrieved",
            }],
        },
    )
    monkeypatch.setattr(
        "backend.maps._geocode",
        lambda place: {
            "place": place,
            "latitude": 48.8 if place == "Paris" else 46.0,
            "longitude": 2.3 if place == "Paris" else 2.0,
            "country_code": "FR",
        },
    )

    result = build_map_data("current affairs in France", [{
        "title": "Protests in Paris as debate continues",
        "description": "Protests in Paris as debate continues.",
        "url": source_url,
    }])

    assert result["country_code"] == "FR"
    assert len(result["events"]) == 1
    assert result["events"][0]["place"] == "Paris"
    assert result["events"][0]["source_url"] == source_url


def test_map_keeps_country_view_when_event_extraction_is_unavailable(monkeypatch):
    def unavailable(*_args):
        raise requests.ConnectionError()

    monkeypatch.setattr("backend.maps.local_ollama_json", unavailable)
    monkeypatch.setattr("backend.maps._geocode", lambda _place: {
        "place": "France",
        "latitude": 46.0,
        "longitude": 2.0,
        "country_code": "FR",
    })

    result = build_map_data("current affairs in France", [{
        "title": "News in France",
        "description": "A retrieved article about France.",
        "url": "https://example.com/france",
    }])

    assert result["country_code"] == "FR"
    assert result["center"] == [46.0, 2.0]
    assert result["events"] == []
    assert result["message"] == "No specific locations found in the results"
