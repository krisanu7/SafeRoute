"""Routing API endpoints (Shortest, Safest, Balanced across India)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from backend.schemas.route_schemas import RouteRequest, RouteResponse
from backend.services.cities_catalog import INDIA_CITIES
from backend.services.geocoding_service import reverse_geocode_india, search_india_places


router = APIRouter(prefix="/api/routes", tags=["Routing"])


@router.post("/calculate", response_model=RouteResponse)
def calculate_routes(payload: RouteRequest, request: Request):
    routing_svc = request.app.state.routing_service
    try:
        return routing_svc.calculate_routes(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Routing error: {exc}") from exc


@router.get("/cities")
def list_cities(q: str = Query(default="", description="Optional city/state filter")):
    query = q.strip().lower()
    if not query:
        return {"count": len(INDIA_CITIES), "cities": INDIA_CITIES}
    filtered = [
        c for c in INDIA_CITIES
        if query in c["name"].lower() or query in c["state"].lower()
    ]
    return {"count": len(filtered), "cities": filtered}


@router.get("/geocode")
def geocode_places(q: str = Query(..., min_length=1, description="Search any Indian place, station, or landmark")):
    results = search_india_places(q)
    return {"query": q, "count": len(results), "results": results}


@router.get("/reverse")
def reverse_place(
    lat: float = Query(..., ge=6.0, le=38.0),
    lon: float = Query(..., ge=68.0, le=98.0),
):
    return reverse_geocode_india(lat, lon)
