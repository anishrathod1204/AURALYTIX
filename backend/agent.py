"""Request routing, source assembly, and grounded answer generation."""

import asyncio
import logging
import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, urlparse

logger = logging.getLogger("auralytix.agent")

try:
    from .llm import synthesize_answer
    from .memory import ContextMemory
    from .insights import build_insights
    from .intent import extract_location
    from .maps import build_map_data
    from .plans import DashboardPlan
    from .routing import classify_intent
    from .storage import append_exchange, get_history, replace_last_exchange_answer, save_query_history
    from .tools import (
        github_repo_analysis, github_repo_target, news_search, provider_diagnostics_snapshot,
        reset_provider_diagnostics, set_provider_diagnostics, weather_info, web_search, youtube_search,
    )
except ImportError:
    from llm import synthesize_answer
    from memory import ContextMemory
    from insights import build_insights
    from intent import extract_location
    from maps import build_map_data
    from plans import DashboardPlan
    from routing import classify_intent
    from storage import append_exchange, get_history, replace_last_exchange_answer, save_query_history
    from tools import (
        github_repo_analysis, github_repo_target, news_search, provider_diagnostics_snapshot,
        reset_provider_diagnostics, set_provider_diagnostics, weather_info, web_search, youtube_search,
    )


def _is_weather_query(query: str) -> bool:
    return bool(re.search(r"\b(weather|forecast|temperature|humidity|wind speed|rainfall|climate)\b", query, re.I))


def _is_news_query(query: str) -> bool:
    explicit_news = bool(re.search(r"\b(news|headlines|breaking|current events)\b", query, re.I))
    if explicit_news:
        return True
    if _is_weather_query(query) or _is_video_query(query):
        return False
    return bool(re.search(r"\b(latest|recent|this week|today|what changed)\b", query, re.I))


def _is_video_query(query: str) -> bool:
    return bool(re.search(r"\b(youtube|videos?|watch|lectures?|tutorials?)\b", query, re.I))


def _weather_city(query: str) -> str:
    return extract_location(query) or ""


def _weather_evidence(weather: Dict[str, Any]) -> str:
    details = []
    if weather.get("temperature") is not None:
        details.append(f"Temperature: {weather['temperature']}°C")
    if weather.get("condition"):
        details.append("Condition: " + str(weather["condition"]))
    if weather.get("humidity") is not None:
        details.append(f"Humidity: {weather['humidity']}%")
    if weather.get("wind_speed") is not None:
        details.append(f"Wind speed: {weather['wind_speed']} m/s")
    if weather.get("observed_at"):
        details.append("Observed at: " + str(weather["observed_at"]))
    return "; ".join(details) or "Weather provider returned current conditions."


def _weather_statistics(weather: Dict[str, Any]) -> Dict[str, Any]:
    points = weather.get("points") or []
    values = []
    for point in points:
        try:
            values.append(float(point["temperature"]))
        except (KeyError, TypeError, ValueError):
            continue
    if not values:
        return {}
    return {
        "sample_count": len(values),
        "low": round(min(values), 1),
        "high": round(max(values), 1),
        "average": round(sum(values) / len(values), 1),
        "range": round(max(values) - min(values), 1),
        "unit": "°C",
    }


def _configured_timeout(name: str, default: float) -> float:
    try:
        return max(5.0, float(os.getenv(name, str(default))))
    except (TypeError, ValueError):
        return default


def _add_source(sources: List[Dict[str, Any]], seen: set, source: Dict[str, Any]) -> None:
    url = source.get("url")
    if url and url not in seen:
        seen.add(url)
        source["reference"] = f"S{len(sources) + 1:02d}"
        sources.append(source)


def _fallback_answer(query: str, sources: List[Dict[str, Any]], weather: Optional[Dict[str, Any]]) -> str:
    if weather and not weather.get("error"):
        details = [f"Current weather in {weather.get('city') or 'the requested place'}: {weather.get('temperature')}°C, {weather.get('condition') or 'conditions unavailable'}. "]
        if weather.get("humidity") is not None:
            details.append(f"Humidity is {weather['humidity']}%. ")
        if weather.get("wind_speed") is not None:
            details.append(f"Wind speed is {weather['wind_speed']} m/s.")
        statistics = _weather_statistics(weather)
        if statistics:
            details.append(
                f" Across the next {statistics['sample_count']} hourly readings, temperatures range from "
                f"{statistics['low']}°C to {statistics['high']}°C, averaging {statistics['average']}°C."
            )
        return "".join(details).strip()
    written_sources = [source for source in sources if source.get("type") != "Video"]
    if not written_sources:
        return (
            "I could not verify this question from current written sources. The search providers returned "
            "no usable pages for this request, so I will not guess at current events or present video titles "
            "as evidence. Check the Search coverage panel for provider timeouts, then try again with a more "
            "specific phrase or open the related YouTube results below."
        )

    lines = [
        "Here is a source-backed brief for: " + query,
        "\nVerified evidence",
    ]
    for source in written_sources[:6]:
        excerpt = (source.get("description") or "").strip()
        site = source.get("site") or ""
        line = f"{source.get('reference')}: {source.get('title') or 'Untitled result'}"
        if site:
            line += f" ({site})"
        if excerpt:
            line += f"\n{excerpt}"
        lines.append(line)
    lines.append(
        "\nNote: The language model was unavailable, so this answer uses the retrieved evidence directly. Open the linked sources for full context and dates."
    )
    return "\n\n".join(lines)


class AuralytixAgent:
    """Run all query types through retrieval, optional specialist APIs, and synthesis."""

    def __init__(self) -> None:
        self._answer_results: Dict[str, Dict[str, Any]] = {}
        self._answer_tasks: Dict[str, asyncio.Task] = {}
        self._memory = ContextMemory()

    def get_answer_update(self, task_id: str) -> Optional[Dict[str, str]]:
        now = time.time()
        for old_id, state in list(self._answer_results.items()):
            if now - state["created_at"] > 900:
                self._answer_results.pop(old_id, None)
                self._answer_tasks.pop(old_id, None)
        state = self._answer_results.get(task_id)
        if state is None:
            return None
        return {"status": state["status"], "answer": state["answer"], "reasoning": state["reasoning"]}

    async def _finish_synthesis(
        self,
        task_id: str,
        query: str,
        session_id: str,
        sources: List[Dict[str, Any]],
        history: List[Dict[str, str]],
    ) -> None:
        state = self._answer_results.get(task_id)
        if state is None:
            return
        answer = None
        try:
            answer = await asyncio.to_thread(synthesize_answer, query, sources, history)
        except Exception:
            answer = None
        if answer:
            try:
                await asyncio.to_thread(replace_last_exchange_answer, session_id, query, answer)
            except Exception:
                pass
        state["answer"] = answer or state["answer"]
        state["reasoning"] = "AI synthesis" if answer else "source-based response"
        state["status"] = "complete"

    async def run(
        self,
        query: str,
        session_id: str,
        modality: str = "text",
        defer_synthesis: bool = False,
    ) -> Dict[str, Any]:
        history = await asyncio.to_thread(get_history, session_id, 10)
        memory_context = await asyncio.to_thread(self._memory.retrieve, session_id, query, 3)
        routing = await asyncio.to_thread(classify_intent, query, history + memory_context)
        route_tools = set(routing.get("tools") or [])
        repository_target = github_repo_target(query)
        repository_query = repository_target is not None
        weather_query = "weather" in route_tools and not repository_query
        news_query = "news" in route_tools and not repository_query
        web_query = True
        video_query = True
        jobs = []
        job_names = []
        if repository_query:
            jobs.append(asyncio.to_thread(github_repo_analysis, query))
            job_names.append("repository")
        if web_query:
            jobs.append(asyncio.to_thread(web_search, query))
            job_names.append("web")
        if weather_query:
            weather_location = (routing.get("entities") or {}).get("location") or _weather_city(query)
            jobs.append(asyncio.to_thread(weather_info, weather_location))
            job_names.append("weather")
        if news_query:
            jobs.append(asyncio.to_thread(news_search, query))
            job_names.append("news")
        if video_query:
            jobs.append(asyncio.to_thread(youtube_search, query))
            job_names.append("videos")

        request_provider_status: Dict[str, str] = {}
        diagnostics_token = set_provider_diagnostics(request_provider_status)
        try:
            job_tasks = [asyncio.create_task(job) for job in jobs]
            request_budget = _configured_timeout("REQUEST_BUDGET_SECONDS", 20.0)
            _, pending = await asyncio.wait(job_tasks, timeout=request_budget) if job_tasks else (set(), set())
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            provider_statuses = provider_diagnostics_snapshot()
        finally:
            reset_provider_diagnostics(diagnostics_token)

        retrieval_deadline_hit = bool(pending)
        retrieved: Dict[str, Any] = {}
        for name, task in zip(job_names, job_tasks):
            if task in pending:
                retrieved[name] = None
                continue
            try:
                retrieved[name] = task.result()
            except Exception:
                retrieved[name] = None

        web_results = retrieved.get("web") if isinstance(retrieved.get("web"), list) else []
        articles = retrieved.get("news") if isinstance(retrieved.get("news"), list) else []
        videos = retrieved.get("videos") if isinstance(retrieved.get("videos"), list) else []
        weather = retrieved.get("weather") if isinstance(retrieved.get("weather"), dict) else None
        repository = retrieved.get("repository") if isinstance(retrieved.get("repository"), dict) else None
        sources: List[Dict[str, Any]] = []
        seen_urls = set()

        for item in (repository or {}).get("sources", []):
            _add_source(sources, seen_urls, {
                "type": item.get("type") or "Repository",
                "title": item.get("title") or "GitHub repository evidence",
                "url": item.get("url"),
                "site": item.get("site") or "GitHub",
                "description": item.get("description") or "",
            })

        for item in web_results:
            _add_source(sources, seen_urls, {
                "type": item.get("type") or "Web",
                "title": item.get("title") or "Untitled result",
                "url": item.get("url"),
                "site": item.get("site") or (urlparse(item.get("url", "")).hostname or ""),
                "description": item.get("snippet") or "",
            })
        for item in articles:
            _add_source(sources, seen_urls, {
                "type": "News",
                "title": item.get("title") or "Untitled article",
                "url": item.get("url"),
                "site": item.get("source") or "",
                "publishedAt": item.get("publishedAt"),
                "description": item.get("description") or "",
            })
        for video in videos:
            _add_source(sources, seen_urls, {
                "type": "Video",
                "title": video.get("title") or "Untitled video",
                "url": video.get("url"),
                "site": video.get("channel") or "YouTube",
            })
        current_affairs_query = bool(re.search(r"\bcurrent affairs?\b|\bcurrent events?\b", query, re.I))
        map_data = None
        if current_affairs_query and routing.get("entities", {}).get("location"):
            try:
                map_sources = [source for source in sources if source.get("type") in {"News", "Web"}]
                map_data = await asyncio.to_thread(build_map_data, query, map_sources)
            except Exception as exc:
                map_data = {
                    "country_name": routing["entities"]["location"],
                    "country_code": None,
                    "center": None,
                    "events": [],
                    "message": "No specific locations found in the results",
                    "error": "The map could not be prepared for this question.",
                }
                logger.warning("Map preparation failed (%s)", type(exc).__name__)
        if weather and not weather.get("error"):
            _add_source(sources, seen_urls, {
                "type": "Weather",
                "title": "Current conditions for " + str(weather.get("city") or "requested location"),
                "url": "https://open-meteo.com/en/docs" if weather.get("provider") == "Open-Meteo" else "https://openweathermap.org/current",
                "site": weather.get("provider") or "Weather provider",
                "description": _weather_evidence(weather),
            })

        answer_sources = [source for source in sources if source.get("type") != "Video"]
        intent_task = routing.get("intent") or ("multi_source" if weather_query and news_query else "general_knowledge")
        answer_pending = False
        answer_task_id = None
        if repository_query and repository and repository.get("error") and not sources:
            answer = str(repository["error"])
            reasoning_state = "repository unavailable"
        elif weather_query and (not weather or weather.get("error")):
            weather_error = (weather or {}).get("error") or "Weather data could not be retrieved right now."
            answer = str(weather_error)
            if web_results:
                answer += " I found related pages below, but they do not confirm current conditions."
            reasoning_state = "specialist data unavailable"
        elif not any(source.get("type") != "Video" for source in sources):
            answer = _fallback_answer(query, sources, weather)
            reasoning_state = "no sources"
        elif defer_synthesis:
            answer = _fallback_answer(query, sources, weather)
            reasoning_state = "AI synthesis pending"
            answer_pending = True
            answer_task_id = str(uuid.uuid4())
        else:
            synthesis_task = asyncio.create_task(asyncio.to_thread(synthesize_answer, query, answer_sources, history))
            try:
                answer = await asyncio.wait_for(
                    synthesis_task,
                    timeout=_configured_timeout("SYNTHESIS_TIMEOUT_SECONDS", 18.0),
                )
            except asyncio.TimeoutError:
                answer = None
            if not answer:
                answer = _fallback_answer(query, sources, weather)
                reasoning_state = "reasoning timeout"
            else:
                reasoning_state = "AI synthesis"
        await asyncio.to_thread(append_exchange, session_id, query, answer)
        if answer_pending and answer_task_id:
            self._answer_results[answer_task_id] = {
                "created_at": time.time(),
                "status": "pending",
                "answer": answer,
                "reasoning": "AI synthesis pending",
            }
            self._answer_tasks[answer_task_id] = asyncio.create_task(
                self._finish_synthesis(answer_task_id, query, session_id, answer_sources, list(history))
            )

        dashboard_data: Dict[str, Any] = {}
        if repository_query and repository:
            dashboard_data["repository"] = {
                "owner": repository.get("owner"),
                "name": repository.get("name"),
                "url": repository.get("url"),
                "branch": repository.get("branch"),
                "language": repository.get("language"),
                "summary": repository.get("summary"),
                "files_analyzed": repository.get("files_analyzed", 0),
                "tree_truncated": repository.get("tree_truncated", False),
                "error": repository.get("error"),
            }
        if articles:
            dashboard_data["articles"] = articles
        dashboard_data["videos"] = videos
        dashboard_data["video_search_url"] = "https://www.youtube.com/results?search_query=" + quote_plus(query)
        if weather and not weather.get("error"):
            dashboard_data["weather"] = weather
            dashboard_data["weather"]["statistics"] = _weather_statistics(weather)
            latitude = weather.get("lat")
            longitude = weather.get("lon")
            try:
                if latitude is not None and longitude is not None:
                    dashboard_data["map_center"] = [float(latitude), float(longitude)]
            except (TypeError, ValueError):
                pass
            if weather.get("chart"):
                dashboard_data["chart"] = weather["chart"]

        components = [{
            "component_id": "summary",
            "type": "summary",
            "title": "Research summary",
            "data_binding": {"result_set": "answer", "fields": ["text"]},
            "source_refs": [source["reference"] for source in sources[:3]],
            "display_options": {"text": answer},
        }]
        if weather and not weather.get("error"):
            if weather.get("chart"):
                components.append({
                    "component_id": "temperature",
                    "type": "chart",
                    "title": "Hourly temperature forecast",
                    "data_binding": {"result_set": "weather", "fields": ["points"]},
                    "source_refs": [source["reference"] for source in sources if source.get("type") == "Weather"],
                    "display_options": {"chart_type": "line", "data": weather.get("chart")},
                })
            if dashboard_data.get("map_center"):
                components.append({
                    "component_id": "location",
                    "type": "map",
                    "title": "Weather location",
                    "data_binding": {"result_set": "weather", "fields": ["latitude", "longitude"]},
                    "display_options": {"center": dashboard_data["map_center"]},
                })
        if map_data:
            dashboard_data["affairs_map"] = map_data
            components.append({
                "component_id": "current-affairs-map",
                "type": "affairs_map",
                "title": "Current affairs map",
                "data_binding": {"result_set": "affairs_map", "fields": ["events"]},
                "display_options": {},
                "source_refs": [source["reference"] for source in sources if source.get("type") in {"News", "Web"}],
            })
        if articles:
            components.append({
                "component_id": "news",
                "type": "news_cards",
                "title": "Latest news",
                "data_binding": {"result_set": "articles", "fields": ["title", "description", "url"]},
                "display_options": {"items": articles},
            })
        if videos:
            components.append({
                "component_id": "videos",
                "type": "video_embed",
                "title": "Related videos",
                "data_binding": {"result_set": "videos", "fields": ["title", "url"]},
                "display_options": {"items": videos},
            })
        graph_recommendations = []
        if weather and weather.get("points"):
            graph_recommendations.append({
                "chart_type": "line",
                "reason": "Hourly temperature is a time series, so a line chart makes changes easy to follow.",
                "result_set": "weather",
                "fields": ["time", "temperature"],
            })
        plan = DashboardPlan.model_validate({
            "request_id": str(uuid.uuid4()),
            "intent": {"task": intent_task, "entities": routing.get("entities") or {}, "time_range": routing.get("time_range") or ""},
            "components": components,
            "graph_recommendations": graph_recommendations,
            "warnings": [],
            "follow_up_suggestions": ["Compare this with another location", "Show more detail"],
        })
        dashboard_data["plan"] = plan.model_dump()
        dashboard_data["route"] = routing
        dashboard_data["insights"] = build_insights(sources, provider_statuses, weather)
        await asyncio.to_thread(self._memory.add, session_id, query, answer[:4000])
        await asyncio.to_thread(save_query_history, session_id, query, modality, intent_task, plan.model_dump())

        def retrieval_status(name: str, items: Any, requested: bool, providers: List[str]) -> str:
            if not requested:
                return "not requested"
            if retrieved.get(name) is None:
                return "timed out" if retrieval_deadline_hit else "unavailable"
            if items:
                return "available"
            attempted = [provider_statuses[key] for key in providers if key in provider_statuses]
            if attempted and all(
                status not in {"returned results", "no results"}
                for status in attempted
            ):
                return "unavailable"
            return "no results"

        dashboard_data["retrieval"] = {
            "deadline_reached": retrieval_deadline_hit,
            "web": retrieval_status("web", web_results, web_query, ["DuckDuckGo", "Bing web", "Wikipedia"]),
            "news": retrieval_status("news", articles, news_query, ["Google News", "Bing news", "GDELT", "DuckDuckGo"]),
            "weather": (
                "not requested" if not weather_query
                else "timed out" if retrieved.get("weather") is None and retrieval_deadline_hit
                else weather.get("provider_status") if weather and weather.get("provider_status") == "timed out"
                else "unavailable" if not weather or weather.get("error")
                else "available"
            ),
            "videos": "not requested" if not video_query else "available" if videos else (
                "timed out" if retrieved.get("videos") is None and retrieval_deadline_hit
                else "unavailable" if provider_statuses.get("YouTube") in {"connection failed", "timed out", "request failed"}
                else "search link available"
            ),
            "providers": provider_statuses,
            "repository": (
                "available" if repository_query and repository and repository.get("files_analyzed")
                else "metadata only" if repository_query and repository and repository.get("url")
                else "unavailable" if repository_query
                else "not requested"
            ),
            "reasoning": reasoning_state,
        }
        return {
            "answer": answer,
            "answer_pending": answer_pending,
            "task_id": answer_task_id,
            "query": query,
            "transcript": query if modality == "voice" else None,
            "modality": modality,
            "session_id": session_id,
            "sources": sources,
            "dashboard_data": dashboard_data,
            "plan": plan.model_dump(),
        }


def clear_session(session_id: str) -> None:
    try:
        from .storage import clear_history
    except ImportError:
        from storage import clear_history
    clear_history(session_id)
