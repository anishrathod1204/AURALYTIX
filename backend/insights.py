"""Pure, data-derived dashboard insights."""

from collections import Counter
from datetime import datetime
from typing import Any, Dict, List
from urllib.parse import urlparse


def build_insights(
    sources: List[Dict[str, Any]],
    provider_statuses: Dict[str, str],
    weather: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Build source mix, domain counts, and honest statistic cards."""
    types = Counter((source.get("type") or "Web") for source in sources)
    domains = Counter(
        (urlparse(str(source.get("url") or "")).hostname or source.get("site") or "Unknown")
        for source in sources
    )
    dates = []
    for source in sources:
        value = source.get("publishedAt")
        if not value:
            continue
        try:
            dates.append(datetime.fromisoformat(str(value).replace("Z", "+00:00")))
        except ValueError:
            continue
    charts = []
    if types:
        charts.append({
            "id": "source-mix",
            "type": "pie",
            "title": "Source mix",
            "why": "Shows the kinds of evidence returned for this request.",
            "labels": list(types.keys()),
            "values": list(types.values()),
            "method": "count by source type",
            "estimated": False,
            "source_refs": [source.get("reference") for source in sources if source.get("reference")],
        })
    if domains:
        top_domains = domains.most_common(8)
        charts.append({
            "id": "top-domains",
            "type": "bar",
            "title": "Sources by domain",
            "why": "Shows which domains contributed evidence.",
            "labels": [item[0] for item in top_domains],
            "values": [item[1] for item in top_domains],
            "method": "count by canonical source domain",
            "estimated": False,
            "source_refs": [source.get("reference") for source in sources if source.get("reference")],
        })
    hourly = (weather or {}).get("hourly") or []
    if len(hourly) >= 2:
        for field, title, chart_type, reason, unit in (
            ("temperature", "Hourly temperature", "line", "Temperature is a time series, so a line chart shows its change over time.", "°C"),
            ("humidity", "Hourly humidity", "line", "Humidity is measured over time, so a line chart preserves its sequence.", "%"),
            ("wind_speed", "Hourly wind speed", "bar", "Wind speed is a measured value for each time point, so bars make comparisons clear.", "m/s"),
            ("precipitation_probability", "Precipitation probability", "bar", "Each hourly probability is a comparable percentage value.", "%"),
        ):
            points = [item for item in hourly if item.get(field) is not None]
            if len(points) < 2:
                continue
            charts.append({
                "id": "weather-" + field,
                "type": chart_type,
                "title": title,
                "why": reason,
                "labels": [str(item.get("time", ""))[-5:] for item in points],
                "values": [float(item[field]) for item in points],
                "unit": unit,
                "method": "Open-Meteo hourly observations",
                "estimated": False,
                "source_refs": [source.get("reference") for source in sources if source.get("type") == "Weather"],
            })
    stats = [
        {"id": "source-count", "label": "Sources returned", "value": len(sources), "unit": "", "estimated": False},
        {"id": "domain-count", "label": "Distinct domains", "value": len(domains), "unit": "", "estimated": False},
        {
            "id": "providers-responded",
            "label": "Provider checks",
            "value": sum(status in {"returned results", "no results", "available"} for status in provider_statuses.values()),
            "unit": "",
            "estimated": False,
        },
    ]
    if dates:
        stats.extend([
            {"id": "newest-source", "label": "Newest dated source", "value": max(dates).date().isoformat(), "unit": "", "estimated": False},
            {"id": "oldest-source", "label": "Oldest dated source", "value": min(dates).date().isoformat(), "unit": "", "estimated": False},
        ])
    notes = []
    if not sources:
        notes.append("No source-backed statistics are available for this request.")
    return {"charts": charts, "stats": stats, "notes": notes}
