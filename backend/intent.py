"""Deterministic, validated intent routing used before provider retrieval."""

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

INTENTS = {
    "general_knowledge", "definition", "how_to_code", "math", "comparison",
    "news", "weather", "video", "github_repo", "finance", "sports",
    "health_science", "follow_up", "greeting_smalltalk", "document_analysis",
    "dataset_analysis", "fact_check", "deep_research", "multi_source",
}
TOOLS = {"web", "wikipedia", "news", "weather", "video", "github", "finance", "calc"}


class RouteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: str
    tools: List[str] = Field(default_factory=list)
    entities: Dict[str, Any] = Field(default_factory=dict)
    time_range: str = ""
    needs_fresh_data: bool = False
    answer_style: str = "brief"
    wants_charts: bool = False
    language: str = "en"
    confidence: float = Field(default=0.75, ge=0, le=1)
    source: str = "rules"


def extract_location(query: str) -> Optional[str]:
    """Extract a location from common preposition and city-first weather queries."""
    match = re.search(r"\b(?:in|for|at|near)\s+(.+)$", query, re.I)
    if match:
        location = match.group(1)
    elif re.search(r"\b(?:weather|forecast|temperature|rain|humidity|wind|climate)\b", query, re.I):
        location = re.sub(
            r"\b(?:what(?:'s| is)?|the|current|today|tomorrow|right now|currently|please|"
            r"weather|forecast|temperature|rain(?:fall)?|humidity|wind(?: speed)?|climate)\b",
            " ",
            query,
            flags=re.I,
        )
    else:
        return None

    location = re.split(
        r"\b(?:and\s+(?:news|headlines)|news|headlines|today|tomorrow|currently|right now|please|this week)\b",
        location,
        maxsplit=1,
        flags=re.I,
    )[0]
    location = re.sub(r"[?.!]+$", "", location).strip(" \t,")
    return location[:100] or None


def _location(query: str) -> Optional[str]:
    return extract_location(query)


def _rules(query: str, history: List[Dict[str, str]]) -> RouteDecision:
    clean = " ".join(query.split())
    lowered = clean.casefold()
    parsed_url = urlparse(clean)
    if re.search(r"^(hi|hello|hey|good morning|good evening|thanks|thank you)\b", lowered):
        return RouteDecision(intent="greeting_smalltalk", answer_style="brief")
    if re.search(r"\d\s*(?:%|percent)|\b(?:plus|minus|times|divided by|of)\b", lowered):
        return RouteDecision(intent="math", tools=["calc"], answer_style="steps")
    if parsed_url.scheme in {"http", "https"}:
        if "github.com" in parsed_url.netloc.casefold():
            return RouteDecision(intent="github_repo", tools=["github"], needs_fresh_data=True, answer_style="detailed")
        return RouteDecision(intent="document_analysis", tools=["web"], needs_fresh_data=True, answer_style="detailed")
    if re.search(r"\b(?:weather|forecast|temperature|rain|humidity|wind|climate)\b", lowered):
        tools = ["weather"]
        if re.search(r"\b(?:news|headlines|latest)\b", lowered):
            tools.append("news")
        return RouteDecision(
            intent="multi_source" if len(tools) > 1 else "weather", tools=tools, entities={"location": _location(clean)},
            needs_fresh_data=True, wants_charts=True,
        )
    if re.search(r"\b(?:news|headlines|breaking|latest|today|this week|what changed|recent|current affairs?|current events?|situation|state of affairs)\b", lowered):
        current_affairs = bool(re.search(r"\bcurrent affairs?\b|\bcurrent events?\b|\bsituation\b|\bstate of affairs\b", lowered))
        tools = ["news", "web"] if current_affairs else ["news"]
        if re.search(r"\b(?:and|plus|also)\b.*\b(?:weather|temperature|forecast)\b", lowered):
            tools.append("weather")
        return RouteDecision(
            intent="multi_source" if len(tools) > 1 else "news", tools=tools,
            entities={"topic": clean, **({"location": _location(clean)} if current_affairs and _location(clean) else {})},
            needs_fresh_data=True,
        )
    if re.search(r"\b(?:video|youtube|watch|tutorial|lecture)\b", lowered):
        return RouteDecision(intent="video", tools=["video"], entities={"topic": clean}, needs_fresh_data=True)
    if re.search(r"\b(?:compare|vs\.?|versus|difference between|better than)\b", lowered):
        return RouteDecision(intent="comparison", tools=["web", "wikipedia"], entities={"topic": clean}, wants_charts=True)
    if re.search(r"\b(?:stock|share price|ticker|nifty|sensex|crypto|bitcoin|exchange rate)\b", lowered):
        return RouteDecision(intent="finance", tools=["finance"], needs_fresh_data=True, wants_charts=True)
    if re.search(r"\b(?:how to|code|error|function|python|javascript|sql|debug)\b", lowered):
        return RouteDecision(intent="how_to_code", tools=["web", "wikipedia"], answer_style="steps")
    if re.search(r"\b(?:what is|define|meaning of|explain)\b", lowered):
        return RouteDecision(intent="definition", tools=["web", "wikipedia"], answer_style="detailed")
    if re.search(r"\b(?:it|that|this|those|them|above|previous|more)\b", lowered) and history:
        return RouteDecision(intent="follow_up", tools=["web", "wikipedia"], entities={"topic": history[-1].get("content", "")[:200]})
    if re.search(r"\b(?:is it true|fact check|verify)\b", lowered):
        return RouteDecision(intent="fact_check", tools=["web", "wikipedia"], needs_fresh_data=True)
    return RouteDecision(intent="general_knowledge", tools=["web", "wikipedia"], entities={"topic": clean})


def classify_intent(query: str, history: List[Dict[str, str]]) -> Dict[str, Any]:
    """Return a JSON-compatible route decision without misclassifying bare nouns as weather."""
    decision = _rules(query, history)
    return decision.model_dump()
