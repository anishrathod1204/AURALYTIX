import pytest
from pydantic import ValidationError

from backend.plans import DashboardPlan, chart_type_is_supported


def _plan(component_type="summary"):
    return {
        "schema_version": "1.0",
        "request_id": "test",
        "intent": {"task": "weather", "entities": {}, "time_range": "today"},
        "components": [{
            "component_id": "one",
            "type": component_type,
            "title": "Result",
            "data_binding": {"result_set": "answer", "fields": ["text"]},
        }],
    }


def test_valid_plan_passes():
    assert DashboardPlan.model_validate(_plan()).schema_version == "1.0"


def test_current_affairs_map_is_a_valid_plan_component():
    plan = DashboardPlan.model_validate(_plan("affairs_map"))
    assert any(component.type == "affairs_map" for component in plan.components)


def test_unknown_component_type_fails():
    with pytest.raises(ValidationError):
        DashboardPlan.model_validate(_plan("unknown"))


def test_chart_rules_follow_data_shape():
    assert chart_type_is_supported("line", {"points": [{"time": "10:00", "temperature": 20}, {"time": "11:00", "temperature": 21}]})
    assert chart_type_is_supported("bar", {"categories": ["Pune", "Mumbai"]})
    assert not chart_type_is_supported("pie", {"points": [{"time": "10:00", "temperature": 20}]})
