"""Open-Meteo weather connector with normalized results and safe failures."""

from datetime import datetime
from typing import Any, Dict, List, Optional

import requests


def _condition(code: Any) -> str:
    descriptions = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Drizzle",
        55: "Dense drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
        61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
        67: "Freezing rain", 71: "Light snow", 73: "Snow", 75: "Heavy snow",
        77: "Snow grains", 80: "Rain showers", 81: "Rain showers",
        82: "Heavy rain showers", 85: "Snow showers", 86: "Heavy snow showers",
        95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail",
    }
    try:
        return descriptions.get(int(code), "Current conditions")
    except (TypeError, ValueError):
        return "Current conditions"


def _points(times: List[Any], values: List[Any], limit: int = 24) -> List[Dict[str, Any]]:
    points = []
    for time_value, temperature in zip(times, values):
        if temperature is None:
            continue
        try:
            points.append({"time": str(time_value), "temperature": float(temperature)})
        except (TypeError, ValueError):
            continue
        if len(points) >= limit:
            break
    return points


def get_weather(place_name: str, timeout: tuple[float, float] = (2.0, 5.0)) -> Dict[str, Any]:
    """Resolve a place and retrieve current plus hourly weather."""
    place = " ".join((place_name or "").strip(" \t\n.,?!").split())
    if len(place) < 2:
        return {"error": "Tell me which city or place to check."}
    try:
        geocode = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": place, "count": 1, "language": "en", "format": "json"},
            timeout=timeout,
        )
        geocode.raise_for_status()
        matches = geocode.json().get("results") or []
        if not matches:
            return {
                "error": f"I could not match '{place}'. Include a city and country if needed.",
                "provider_status": "no results",
            }
        location = matches[0]
        forecast = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
                "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation_probability",
                "forecast_days": 2,
                "timezone": "auto",
                "wind_speed_unit": "ms",
            },
            timeout=timeout,
        )
        forecast.raise_for_status()
        payload = forecast.json()
        current = payload.get("current") or {}
        hourly = payload.get("hourly") or {}
        times = hourly.get("time") or []
        values = hourly.get("temperature_2m") or []
        humidity_values = hourly.get("relative_humidity_2m") or []
        wind_values = hourly.get("wind_speed_10m") or []
        precipitation_values = hourly.get("precipitation_probability") or []
        current_time = current.get("time")
        if current_time:
            try:
                current_dt = datetime.fromisoformat(current_time)
                offset = next(
                    (i for i, value in enumerate(times) if datetime.fromisoformat(value) >= current_dt),
                    0,
                )
                times = times[offset:]
                values = values[offset:]
                humidity_values = humidity_values[offset:]
                wind_values = wind_values[offset:]
                precipitation_values = precipitation_values[offset:]
            except (TypeError, ValueError):
                pass
        return {
            "location_name": ", ".join(
                part for part in [location.get("name"), location.get("admin1"), location.get("country")] if part
            ),
            "city": location.get("name") or place,
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
            "lat": location.get("latitude"),
            "lon": location.get("longitude"),
            "current_temperature": current.get("temperature_2m"),
            "temperature": current.get("temperature_2m"),
            "condition": _condition(current.get("weather_code")),
            "humidity": current.get("relative_humidity_2m"),
            "wind_speed": current.get("wind_speed_10m"),
            "observed_at": current.get("time"),
            "points": _points(times, values),
            "hourly": [
                {
                    "time": str(time_value),
                    "temperature": values[index] if index < len(values) else None,
                    "humidity": humidity_values[index] if index < len(humidity_values) else None,
                    "wind_speed": wind_values[index] if index < len(wind_values) else None,
                    "precipitation_probability": precipitation_values[index] if index < len(precipitation_values) else None,
                }
                for index, time_value in enumerate(times[:24])
            ],
            "provider": "Open-Meteo",
        }
    except requests.Timeout as exc:
        return {
            "error": f"Weather data is temporarily unavailable ({type(exc).__name__}).",
            "provider_status": "timed out",
        }
    except requests.ConnectionError as exc:
        return {
            "error": f"Weather data is temporarily unavailable ({type(exc).__name__}).",
            "provider_status": "connection failed",
        }
    except requests.RequestException as exc:
        return {
            "error": f"Weather data is temporarily unavailable ({type(exc).__name__}).",
            "provider_status": "request failed",
        }
    except (ValueError, KeyError, TypeError) as exc:
        return {
            "error": f"Weather data returned an invalid response ({type(exc).__name__}).",
            "provider_status": "invalid response",
        }
