import requests

from backend.charting import allowed_chart_types, recommend_charts


def test_chart_type_rules_match_the_data_shape():
    assert allowed_chart_types("time_series") == ["line", "area"]
    assert allowed_chart_types("categories") == ["bar"]
    assert allowed_chart_types("shares") == ["pie"]
    assert allowed_chart_types("two_numeric_fields") == ["scatter"]
    assert allowed_chart_types("numeric_list") == ["histogram"]
    assert allowed_chart_types("none") == []


def test_unsupported_numbers_use_an_honest_source_count_fallback(monkeypatch):
    monkeypatch.setattr(
        "backend.charting.local_ollama_json",
        lambda *_args: {
            "kind": "categories",
            "labels": ["Revenue"],
            "values": [99],
            "x_values": [],
            "x_label": "",
            "y_label": "",
            "recommendations": [{"chart_type": "bar", "reason": "Compare the values."}],
        },
    )

    result = recommend_charts("Revenue changed.", [{
        "type": "News",
        "title": "Revenue data",
        "description": "Revenue changed by 42 percent.",
    }], {})

    assert result["message"] == "No chartable data found for this question"
    assert result["data"]["fallback"] is True
    assert result["data"]["labels"] == ["News"]
    assert result["data"]["values"] == [1]


def test_time_labels_override_an_incompatible_llm_chart_choice(monkeypatch):
    monkeypatch.setattr(
        "backend.charting.local_ollama_json",
        lambda *_args: {
            "kind": "categories",
            "labels": ["10:00", "11:00"],
            "values": [20, 21],
            "x_values": [],
            "x_label": "",
            "y_label": "",
            "recommendations": [{"chart_type": "bar", "reason": "Compare these values."}],
        },
    )

    result = recommend_charts("", [{
        "type": "Web",
        "title": "Hourly measurements",
        "description": "10:00 was 20 and 11:00 was 21.",
    }], {})

    assert result["data"]["kind"] == "time_series"
    assert [item["chart_type"] for item in result["recommendations"]] == ["line", "area"]


def test_unavailable_llm_retries_then_returns_explicit_source_count_fallback(monkeypatch):
    attempts = []

    def unavailable(*_args):
        attempts.append(1)
        raise requests.ConnectionError("Ollama is unavailable")

    monkeypatch.setattr("backend.charting.local_ollama_json", unavailable)
    sources = [{"type": "Web"}, {"type": "Web"}, {"type": "Video"}]

    result = recommend_charts("Explain this topic.", sources, {})

    assert len(attempts) == 2
    assert result["data"]["fallback"] is True
    assert result["data"]["labels"] == ["Web", "Video"]
    assert result["data"]["values"] == [2, 1]
    assert result["recommendations"][0]["chart_type"] == "bar"
    assert "counts retrieved sources only" in result["warning"]
