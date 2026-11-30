from datetime import datetime, timedelta

import requests

from backend.connectors.weather import get_weather


class MockResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_weather_returns_next_24_hourly_readings(monkeypatch):
    current_time = datetime(2026, 11, 29, 10)
    forecast_times = [
        (current_time.replace(hour=0) + timedelta(hours=index)).isoformat()
        for index in range(48)
    ]
    responses = iter([
        MockResponse({"results": [{
            "name": "Pune", "admin1": "Maharashtra", "country": "India",
            "latitude": 18.5, "longitude": 73.8,
        }]}),
        MockResponse({
            "current": {
                "time": current_time.isoformat(),
                "temperature_2m": 25,
                "weather_code": 1,
            },
            "hourly": {
                "time": forecast_times,
                "temperature_2m": list(range(48)),
            },
        }),
    ])
    monkeypatch.setattr("backend.connectors.weather.requests.get", lambda *args, **kwargs: next(responses))

    result = get_weather("Pune")

    assert result["city"] == "Pune"
    assert result["temperature"] == 25
    assert result["condition"] == "Mainly clear"
    assert len(result["points"]) == 24
    assert result["points"][0]["time"] == current_time.isoformat()
    assert result["points"][-1]["time"] == (current_time + timedelta(hours=23)).isoformat()


def test_weather_timeout_is_reported_in_provider_status(monkeypatch):
    def timeout(*_args, **_kwargs):
        raise requests.Timeout()

    monkeypatch.setattr("backend.connectors.weather.requests.get", timeout)

    result = get_weather("Pune")

    assert result["provider_status"] == "timed out"
    assert "temporarily unavailable" in result["error"]
