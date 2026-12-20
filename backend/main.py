"""Phase 14: FastAPI entrypoint for SafeRoute AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes import accidents, dashboard, routing, weather
from backend.services.accident_service import AccidentService
from backend.services.routing_service import IndiaRoutingService
from backend.services.weather_service import WeatherService


@asynccontextmanager
async def lifespan(app: FastAPI):
    weather_svc = WeatherService()
    accident_svc = AccidentService()
    routing_svc = IndiaRoutingService(weather_service=weather_svc)
    app.state.weather_service = weather_svc
    app.state.accident_service = accident_svc
    app.state.routing_service = routing_svc
    yield


app = FastAPI(
    title="SafeRoute AI API",
    description="India-Wide Road Safety & Weather-Aware Route Recommendation System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routing.router)
app.include_router(weather.router)
app.include_router(accidents.router)
app.include_router(dashboard.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "SafeRoute AI"}
