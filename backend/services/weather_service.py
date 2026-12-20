"""Weather data & risk query service backed by Phase 10 India-wide dataset."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from scripts.weather_risk_engine import chord_to_km, latlon_to_ecef_unit


BASE_DIR = Path(__file__).resolve().parent.parent.parent
WEATHER_DIR = BASE_DIR / "dataset" / "weather_india"
HOURLY_PARQUET = WEATHER_DIR / "india_weather_hourly_risk.parquet"
PROFILE_PARQUET = WEATHER_DIR / "india_weather_grid_risk_profile.parquet"


class WeatherService:
    """In-memory India-wide hourly weather & grid-profile query engine."""

    def __init__(self) -> None:
        self.hourly_df = pd.read_parquet(HOURLY_PARQUET)
        self.hourly_df["time"] = pd.to_datetime(self.hourly_df["time"])
        self.profile_df = pd.read_parquet(PROFILE_PARQUET)

        self.available_times = pd.DatetimeIndex(
            sorted(self.hourly_df["time"].unique())
        )
        self.latest_time = self.available_times[-1]

        # Pre-index hourly snapshots by timestamp for fast vector lookup
        self.max_grid_id = int(self.profile_df["grid_id"].max())
        self.grid_xyz = latlon_to_ecef_unit(
            self.profile_df["grid_latitude"].to_numpy(dtype=float),
            self.profile_df["grid_longitude"].to_numpy(dtype=float),
        )
        self.grid_tree = cKDTree(self.grid_xyz)

    def resolve_timestamp(self, timestamp_str: str) -> pd.Timestamp:
        if not timestamp_str or timestamp_str.lower() == "latest":
            return self.latest_time
        req = pd.to_datetime(timestamp_str)
        idx = int(np.argmin(np.abs(self.available_times - req)))
        return self.available_times[idx]

    def get_grid_weather_vector(self, timestamp_str: str) -> tuple[pd.Timestamp, np.ndarray]:
        """Return (resolved_timestamp, risk_array indexed by grid_id 0..max_grid_id)."""
        ts = self.resolve_timestamp(timestamp_str)
        snap = self.hourly_df[self.hourly_df["time"] == ts]
        vec = np.zeros(self.max_grid_id + 1, dtype=np.float32)
        gids = snap["grid_id"].to_numpy(dtype=int)
        vals = snap["weather_risk_score"].to_numpy(dtype=np.float32)
        vec[gids] = vals
        return ts, vec

    def get_timestamps(self, limit: int = 168) -> list[str]:
        """Return recent available hourly timestamps (ISO strings)."""
        tail = self.available_times[-limit:]
        return [ts.strftime("%Y-%m-%dT%H:%M") for ts in tail]

    def get_grid_snapshot(self, timestamp_str: str = "latest") -> dict:
        ts = self.resolve_timestamp(timestamp_str)
        snap = self.hourly_df[self.hourly_df["time"] == ts].merge(
            self.profile_df[["grid_id", "mean_weather_risk", "p90_weather_risk", "fog_hours_pct"]],
            on="grid_id",
            how="left",
        )
        records = snap[[
            "grid_id", "grid_latitude", "grid_longitude", "region",
            "temperature_2m", "relative_humidity_2m", "precipitation",
            "wind_speed_10m", "wind_gusts_10m", "visibility",
            "weather_code", "weather_risk_score", "weather_risk_level",
            "mean_weather_risk", "p90_weather_risk", "fog_hours_pct",
        ]].to_dict("records")
        return {
            "timestamp": ts.strftime("%Y-%m-%dT%H:%M"),
            "grid_count": len(records),
            "points": records,
        }

    def get_regional_summary(self) -> list[dict]:
        reg = (
            self.profile_df.groupby("region", as_index=False)
            .agg(
                grid_points=("grid_id", "count"),
                mean_weather_risk=("mean_weather_risk", "mean"),
                p90_weather_risk=("p90_weather_risk", "mean"),
                max_weather_risk=("max_weather_risk", "max"),
                fog_hours_pct=("fog_hours_pct", "mean"),
                morning_fog_window_risk=("morning_fog_window_risk", "mean"),
                mean_temp_c=("mean_temp_c", "mean"),
                min_visibility_m=("min_visibility_m", "min"),
            )
            .round(2)
            .sort_values("p90_weather_risk", ascending=False)
        )
        return reg.to_dict("records")

    def get_point_weather(self, lat: float, lon: float, timestamp_str: str = "latest") -> dict:
        ts = self.resolve_timestamp(timestamp_str)
        pt_xyz = latlon_to_ecef_unit(np.array([lat]), np.array([lon]))
        chord_d, idx = self.grid_tree.query(pt_xyz, k=1)
        dist_km = float(chord_to_km(chord_d)[0])
        grid_row = self.profile_df.iloc[int(idx[0])]
        gid = int(grid_row["grid_id"])

        snap = self.hourly_df[
            (self.hourly_df["time"] == ts) & (self.hourly_df["grid_id"] == gid)
        ].iloc[0]

        return {
            "timestamp": ts.strftime("%Y-%m-%dT%H:%M"),
            "grid_id": gid,
            "grid_latitude": float(grid_row["grid_latitude"]),
            "grid_longitude": float(grid_row["grid_longitude"]),
            "region": str(grid_row["region"]),
            "distance_km": round(dist_km, 2),
            "temperature_2m": float(snap["temperature_2m"]),
            "relative_humidity_2m": float(snap["relative_humidity_2m"]),
            "precipitation": float(snap["precipitation"]),
            "wind_speed_10m": float(snap["wind_speed_10m"]),
            "wind_gusts_10m": float(snap["wind_gusts_10m"]),
            "visibility": float(snap["visibility"]),
            "weather_code": int(snap["weather_code"]),
            "weather_risk_score": float(snap["weather_risk_score"]),
            "weather_risk_level": str(snap["weather_risk_level"]),
            "seasonal_p90_risk": float(grid_row["p90_weather_risk"]),
        }
