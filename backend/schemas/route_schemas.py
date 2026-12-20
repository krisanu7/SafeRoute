"""Pydantic schemas for SafeRoute AI FastAPI backend."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class CoordinateInput(BaseModel):
    lat: float = Field(..., ge=6.0, le=38.0, description="Latitude in India bounds")
    lon: float = Field(..., ge=68.0, le=98.0, description="Longitude in India bounds")
    label: str | None = None


class RouteRequest(BaseModel):
    origin: CoordinateInput
    destination: CoordinateInput
    timestamp: str = Field(
        default="latest",
        description="Hourly weather timestamp (ISO) or 'latest'",
    )
    use_dynamic_weather: bool = True
    use_accident_risk: bool = True


class RiskBreakdown(BaseModel):
    static_risk: float
    accident_risk: float
    weather_risk: float
    final_risk: float
    max_segment_risk: float


class RouteSegmentSummary(BaseModel):
    edge_id: int
    name: str | None = None
    ref: str | None = None
    highway: str
    length_km: float
    static_risk: float
    accident_risk: float
    weather_risk: float
    final_risk: float
    accident_count: int


class RouteOption(BaseModel):
    route_type: Literal["shortest", "safest", "balanced"]
    label: str
    distance_km: float
    travel_time_min: float
    edge_count: int
    node_count: int
    risk_breakdown: RiskBreakdown
    coordinates: list[list[float]]
    segment_risks: list[float]
    top_risk_segments: list[RouteSegmentSummary]


class RouteResponse(BaseModel):
    origin_snapped: CoordinateInput
    destination_snapped: CoordinateInput
    origin_snap_km: float
    destination_snap_km: float
    weather_timestamp: str
    routes: list[RouteOption]
    comparison_notes: list[str]
