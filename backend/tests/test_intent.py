from backend.intent import classify_intent


def test_bare_place_is_general_knowledge():
    decision = classify_intent("Pune", [])
    assert decision["intent"] == "general_knowledge"
    assert "weather" not in decision["tools"]


def test_explicit_weather_routes_to_weather():
    decision = classify_intent("weather in Pune", [])
    assert decision["intent"] == "weather"
    assert decision["tools"] == ["weather"]
    assert decision["entities"]["location"] == "Pune"


def test_city_first_weather_query_extracts_the_location():
    decision = classify_intent("pune weather", [])
    assert decision["intent"] == "weather"
    assert decision["entities"]["location"] == "pune"


def test_weather_location_keeps_country_and_removes_time_context():
    decision = classify_intent("weather in Pune, India today", [])
    assert decision["entities"]["location"] == "Pune, India"


def test_weather_and_news_routes_multiple_tools():
    decision = classify_intent("Weather in Pune and news there", [])
    assert decision["intent"] == "multi_source"
    assert decision["tools"] == ["weather", "news"]


def test_video_does_not_route_weather():
    decision = classify_intent("tutorial videos on Python", [])
    assert decision["intent"] == "video"
    assert decision["tools"] == ["video"]


def test_current_affairs_routes_news_and_web_for_map_evidence():
    decision = classify_intent("current affairs in France", [])
    assert decision["tools"] == ["news", "web"]
    assert decision["entities"]["location"] == "France"


def test_country_situation_requests_web_and_recent_news():
    decision = classify_intent("India Situation", [])
    assert decision["intent"] == "multi_source"
    assert decision["tools"] == ["news", "web"]
