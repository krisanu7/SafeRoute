"""Phase 10: Vectorized India-wide weather risk engine & spatial-temporal matcher.

Supports all 7 road-weather hazard dimensions:
- Rainfall (rain, showers)
- Heavy precipitation & snowfall (precipitation, snowfall)
- Wind speed (wind_speed_10m)
- Wind gusts (wind_gusts_10m)
- Temperature extremes / black-ice risk (temperature_2m)
- Visibility (visibility in meters)
- WMO weather condition codes (weather_code)

Uses a 3D unit-sphere cKDTree for accurate great-circle distance matching
across all Indian latitudes (6.5N to 37.5N) and k=4 Inverse Distance Weighting
(IDW) for smooth spatial interpolation onto road segments.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


EARTH_RADIUS_KM = 6371.0088

WMO_CODE_RISK_MAP = {
    0: 0, 1: 0, 2: 5, 3: 8,
    45: 35, 48: 48,
    51: 12, 53: 22, 55: 32,
    56: 40, 57: 52,
    61: 20, 63: 38, 65: 58,
    66: 55, 67: 72,
    71: 35, 73: 52, 75: 70, 77: 42,
    80: 25, 81: 42, 82: 65,
    85: 50, 86: 72,
    95: 70, 96: 82, 99: 92,
}


def latlon_to_ecef_unit(lat_deg: np.ndarray, lon_deg: np.ndarray) -> np.ndarray:
    """Convert geographic (lat, lon) in degrees to 3D unit-sphere coordinates."""
    lat_r = np.radians(lat_deg)
    lon_r = np.radians(lon_deg)
    cos_lat = np.cos(lat_r)
    return np.column_stack([
        cos_lat * np.cos(lon_r),
        cos_lat * np.sin(lon_r),
        np.sin(lat_r),
    ])


def chord_to_km(chord_dist: np.ndarray) -> np.ndarray:
    """Convert Euclidean chord distance on a unit sphere to great-circle km."""
    half_chord = np.clip(chord_dist / 2.0, 0.0, 1.0)
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(half_chord)


def compute_weather_risk_vectorized(df: pd.DataFrame) -> pd.DataFrame:
    """Compute component and overall weather risk scores (0-100) vectorized."""
    out = df.copy()

    precip = pd.to_numeric(out.get("precipitation", 0.0), errors="coerce").fillna(0.0).to_numpy()
    rain = pd.to_numeric(out.get("rain", 0.0), errors="coerce").fillna(0.0).to_numpy()
    showers = pd.to_numeric(out.get("showers", 0.0), errors="coerce").fillna(0.0).to_numpy()
    snowfall = pd.to_numeric(out.get("snowfall", 0.0), errors="coerce").fillna(0.0).to_numpy()
    wind = pd.to_numeric(out.get("wind_speed_10m", 0.0), errors="coerce").fillna(0.0).to_numpy()
    gusts = pd.to_numeric(out.get("wind_gusts_10m", 0.0), errors="coerce").fillna(0.0).to_numpy()
    temp = pd.to_numeric(out.get("temperature_2m", 25.0), errors="coerce").fillna(25.0).to_numpy()
    vis = pd.to_numeric(out.get("visibility", 10000.0), errors="coerce").fillna(10000.0).to_numpy()
    humidity = pd.to_numeric(out.get("relative_humidity_2m", 50.0), errors="coerce").fillna(50.0).to_numpy()
    codes = pd.to_numeric(out.get("weather_code", 0), errors="coerce").fillna(0).astype(int)

    # 1. Precipitation / rainfall / snowfall risk (0-100)
    rain_intensity = np.maximum(precip, rain + showers)
    precip_risk = np.select(
        [
            rain_intensity <= 0.1,
            rain_intensity <= 2.0,
            rain_intensity <= 7.5,
            rain_intensity <= 15.0,
            rain_intensity <= 30.0,
        ],
        [0.0, 20.0, 42.0, 65.0, 82.0],
        default=95.0,
    )
    snow_risk = np.select(
        [snowfall <= 0.0, snowfall <= 0.5, snowfall <= 2.0],
        [0.0, 45.0, 72.0],
        default=92.0,
    )
    precip_risk = np.maximum(precip_risk, snow_risk)

    # 2. Visibility risk (0-100) - critical for winter fog in Northern India
    vis_risk = np.select(
        [vis < 200.0, vis < 500.0, vis < 1000.0, vis < 2000.0, vis < 5000.0],
        [90.0, 72.0, 52.0, 32.0, 12.0],
        default=0.0,
    )
    # Slight damp/mist bump when humidity >= 95% and visibility < 5 km
    vis_risk = np.where((humidity >= 95.0) & (vis < 5000.0), np.maximum(vis_risk, 25.0), vis_risk)

    # 3. Wind & gust risk (0-100)
    wind_risk = np.select(
        [wind < 15.0, wind < 30.0, wind < 50.0, wind < 70.0],
        [0.0, 15.0, 38.0, 65.0],
        default=88.0,
    )
    gust_risk = np.select(
        [gusts < 25.0, gusts < 45.0, gusts < 65.0, gusts < 90.0],
        [0.0, 18.0, 42.0, 68.0],
        default=90.0,
    )
    combined_wind_risk = np.maximum(wind_risk, gust_risk)

    # 4. Temperature risk (0-100): black ice / freezing in Himalayas + extreme heat
    temp_risk = np.select(
        [temp <= 0.0, temp <= 3.0, temp >= 45.0, temp >= 41.0],
        [65.0, 35.0, 45.0, 22.0],
        default=0.0,
    )

    # 5. WMO weather code risk (0-100)
    code_risk = codes.map(WMO_CODE_RISK_MAP).fillna(10.0).to_numpy(dtype=float)

    weighted = (
        0.28 * precip_risk
        + 0.24 * vis_risk
        + 0.22 * code_risk
        + 0.16 * combined_wind_risk
        + 0.10 * temp_risk
    )
    # Severe single-hazard floor so dense fog / snow / cyclone / storm isn't diluted
    max_comp = np.maximum.reduce([precip_risk, vis_risk, combined_wind_risk, temp_risk, code_risk])
    weather_score = np.clip(np.maximum(weighted, 0.72 * max_comp), 0.0, 100.0).round(2)

    out["precip_risk"] = precip_risk.round(2)
    out["visibility_risk"] = vis_risk.round(2)
    out["wind_risk"] = combined_wind_risk.round(2)
    out["temp_risk"] = temp_risk.round(2)
    out["weather_code_risk"] = code_risk.round(2)
    out["weather_risk_score"] = weather_score
    out["weather_risk_level"] = pd.cut(
        weather_score,
        bins=[-0.01, 20.0, 45.0, 70.0, 100.01],
        labels=["Low", "Medium", "High", "Very High"],
    ).astype(str)
    return out


def match_roads_to_weather_grid(
    road_lats: np.ndarray,
    road_lons: np.ndarray,
    grid_snapshot_df: pd.DataFrame,
    k: int = 4,
) -> pd.DataFrame:
    """Match road segment midpoints to k-nearest weather grid points via 3D-sphere IDW."""
    grid = grid_snapshot_df.reset_index(drop=True)
    k_eff = min(k, len(grid))

    grid_xyz = latlon_to_ecef_unit(
        grid["grid_latitude"].to_numpy(dtype=float),
        grid["grid_longitude"].to_numpy(dtype=float),
    )
    road_xyz = latlon_to_ecef_unit(
        np.asarray(road_lats, dtype=float),
        np.asarray(road_lons, dtype=float),
    )

    tree = cKDTree(grid_xyz)
    chord_dists, indices = tree.query(road_xyz, k=k_eff)
    if k_eff == 1:
        chord_dists = chord_dists[:, np.newaxis]
        indices = indices[:, np.newaxis]

    dists_km = chord_to_km(chord_dists)
    weights = 1.0 / np.maximum(dists_km, 0.5) ** 2
    weights = weights / weights.sum(axis=1, keepdims=True)

    nearest_idx = indices[:, 0]
    result = pd.DataFrame({
        "matched_grid_id": grid["grid_id"].to_numpy()[nearest_idx],
        "matched_weather_grid_latitude": grid["grid_latitude"].to_numpy()[nearest_idx],
        "matched_weather_grid_longitude": grid["grid_longitude"].to_numpy()[nearest_idx],
        "matched_weather_region": grid["region"].to_numpy()[nearest_idx],
        "weather_grid_distance_km": np.round(dists_km[:, 0], 2),
        "weather_code": grid["weather_code"].to_numpy()[nearest_idx],
    })

    interp_cols = [
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "rain",
        "showers",
        "snowfall",
        "wind_speed_10m",
        "wind_gusts_10m",
        "visibility",
        "weather_risk_score",
    ]
    for col in interp_cols:
        if col in grid.columns:
            vals = grid[col].to_numpy(dtype=float)[indices]
            result[col] = np.round((vals * weights).sum(axis=1), 3)

    if "weather_risk_score" in result.columns:
        result["weather_risk_score"] = result["weather_risk_score"].clip(0.0, 100.0).round(2)

    return result
