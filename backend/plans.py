"""Validated dashboard response contracts and chart recommendation rules."""

from typing import Any, Dict, List, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

ComponentType = Literal["summary", "chart", "map", "affairs_map", "news_cards", "video_embed"]
ChartType = Literal["bar", "line", "pie", "scatter", "area", "table"]


class DataBinding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    result_set: str
    fields: List[str] = Field(default_factory=list)


class DashboardComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    component_id: str
    type: ComponentType
    title: str
    data_binding: DataBinding
    source_refs: List[str] = Field(default_factory=list)
    display_options: Dict[str, Any] = Field(default_factory=dict)


class GraphRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chart_type: ChartType
    reason: str
    result_set: str
    fields: List[str] = Field(default_factory=list)


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: str
    entities: Dict[str, Any] = Field(default_factory=dict)
    time_range: str = ""


class DashboardPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.0"] = "1.0"
    request_id: str
    intent: Intent
    components: List[DashboardComponent] = Field(default_factory=list)
    graph_recommendations: List[GraphRecommendation] = Field(default_factory=list, max_length=3)
    warnings: List[str] = Field(default_factory=list)
    follow_up_suggestions: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_summary(self) -> "DashboardPlan":
        if not any(component.type == "summary" for component in self.components):
            self.components.insert(0, DashboardComponent(
                component_id="summary",
                type="summary",
                title="Research summary",
                data_binding=DataBinding(result_set="answer", fields=["text"]),
            ))
        return self


def chart_type_is_supported(chart_type: str, result: Any) -> bool:
    """Check that the requested visualization matches the result shape."""
    if chart_type == "table":
        return True
    if not isinstance(result, dict):
        return False
    points = result.get("points") or result.get("chart")
    if chart_type in {"line", "area"}:
        return isinstance(points, list) and len(points) >= 2
    if chart_type == "pie":
        return isinstance(result.get("shares"), list) and len(result["shares"]) >= 2
    if chart_type == "bar":
        return isinstance(result.get("categories"), list) and len(result["categories"]) >= 2
    if chart_type == "scatter":
        return isinstance(result.get("points"), list) and all(
            isinstance(item, dict) and "x" in item and "y" in item for item in result["points"]
        )
    return False
