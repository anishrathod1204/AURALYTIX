from backend.insights import build_insights


def test_insights_are_derived_from_sources():
    result = build_insights([
        {"type": "News", "url": "https://example.com/a", "publishedAt": "2026-01-02T00:00:00Z", "reference": "S01"},
        {"type": "Web", "url": "https://example.com/b", "publishedAt": "2026-01-01T00:00:00Z", "reference": "S02"},
    ], {"News": "returned results"})
    assert result["stats"][0]["value"] == 2
    assert result["stats"][1]["value"] == 1
    assert result["charts"][0]["labels"] == ["News", "Web"]


def test_weather_insights_are_derived_from_hourly_values():
    result = build_insights(
        [{"type": "Weather", "url": "https://open-meteo.com/en/docs", "reference": "S01"}],
        {"Open-Meteo": "returned results"},
        {"hourly": [
            {"time": "2026-01-01T10:00", "temperature": 20, "humidity": 50},
            {"time": "2026-01-01T11:00", "temperature": 21, "humidity": 55},
        ]},
    )
    charts = {chart["id"]: chart for chart in result["charts"]}
    assert charts["weather-temperature"]["values"] == [20.0, 21.0]
    assert charts["weather-humidity"]["values"] == [50.0, 55.0]
