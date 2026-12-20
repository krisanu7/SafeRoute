"""Accident history & hotspot API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request


router = APIRouter(prefix="/api/accidents", tags=["Accidents"])


@router.get("/summary")
def get_accident_summary(request: Request):
    return request.app.state.accident_service.get_summary()


@router.get("/hotspots")
def get_accident_hotspots(request: Request, limit: int = Query(default=100, ge=1, le=200)):
    return {"hotspots": request.app.state.accident_service.get_hotspots(limit=limit)}


@router.get("/clusters")
def get_accident_clusters(request: Request):
    return {"clusters": request.app.state.accident_service.get_clusters()}


@router.get("/nearby")
def get_nearby_accidents(
    request: Request,
    lat: float = Query(..., ge=6.0, le=38.0),
    lon: float = Query(..., ge=68.0, le=98.0),
    radius_km: float = Query(default=15.0, ge=1.0, le=100.0),
    limit: int = Query(default=50, ge=1, le=200),
):
    return request.app.state.accident_service.get_nearby(
        lat=lat, lon=lon, radius_km=radius_km, limit=limit
    )
