"""System overview dashboard API endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_dashboard_overview(request: Request):
    routing_svc = request.app.state.routing_service
    weather_svc = request.app.state.weather_service
    accident_svc = request.app.state.accident_service
    return {
        "system": "SafeRoute AI — India-Wide Road Safety & Weather-Aware Routing",
        "road_network": routing_svc.get_network_stats(),
        "weather": {
            "grid_points": int(len(weather_svc.profile_df)),
            "hourly_rows": int(len(weather_svc.hourly_df)),
            "time_start": weather_svc.available_times[0].strftime("%Y-%m-%dT%H:%M"),
            "time_end": weather_svc.latest_time.strftime("%Y-%m-%dT%H:%M"),
            "regions": weather_svc.get_regional_summary(),
        },
        "accidents": accident_svc.get_summary(),
    }
