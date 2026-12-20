"""Weather API endpoints for India-wide grid and point queries."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request


router = APIRouter(prefix="/api/weather", tags=["Weather"])


@router.get("/timestamps")
def get_timestamps(request: Request, limit: int = Query(default=168, ge=1, le=2280)):
    svc = request.app.state.weather_service
    return {
        "latest": svc.latest_time.strftime("%Y-%m-%dT%H:%M"),
        "timestamps": svc.get_timestamps(limit=limit),
    }


@router.get("/grid")
def get_weather_grid(request: Request, timestamp: str = Query(default="latest")):
    svc = request.app.state.weather_service
    return svc.get_grid_snapshot(timestamp_str=timestamp)


@router.get("/regions")
def get_regional_summary(request: Request):
    svc = request.app.state.weather_service
    return {"regions": svc.get_regional_summary()}


@router.get("/point")
def get_point_weather(
    request: Request,
    lat: float = Query(..., ge=6.0, le=38.0),
    lon: float = Query(..., ge=68.0, le=98.0),
    timestamp: str = Query(default="latest"),
):
    svc = request.app.state.weather_service
    return svc.get_point_weather(lat=lat, lon=lon, timestamp_str=timestamp)
