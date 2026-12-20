"""Phase 10: Time-associated India-wide weather risk builder & road integrator.

1. Computes vectorized weather risk scores across all hourly timestamps in
   dataset/weather_india/india_weather_nationwide.parquet (all 362 India-land
   grid points, covering South, West, Central, East, Northeast, North, Himalayas).
2. Saves both:
   - india_weather_hourly_risk.parquet (full time-indexed grid risk)
   - india_weather_grid_risk_profile.parquet (per-grid time-of-day & hazard profile)
3. Integrates time-specific or profile weather risk onto road segments using
   3D-sphere k=4 IDW matching (fixing the old Bay-of-Bengal (18, 92) mismatch).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from weather_risk_engine import (
    compute_weather_risk_vectorized,
    match_roads_to_weather_grid,
)


BASE_DIR = Path(__file__).resolve().parent.parent
WEATHER_DIR = BASE_DIR / "dataset" / "weather_india"
ROAD_DIR = BASE_DIR / "dataset" / "road_network"

NATIONWIDE_PARQUET = WEATHER_DIR / "india_weather_nationwide.parquet"
HOURLY_RISK_PARQUET = WEATHER_DIR / "india_weather_hourly_risk.parquet"
GRID_PROFILE_PARQUET = WEATHER_DIR / "india_weather_grid_risk_profile.parquet"


def build_hourly_and_profile_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute hourly weather risk across India and build per-grid time profiles."""
    if not NATIONWIDE_PARQUET.exists():
        raise FileNotFoundError(f"Nationwide weather parquet missing: {NATIONWIDE_PARQUET}")

    df = pd.read_parquet(NATIONWIDE_PARQUET)
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    df = df.dropna(subset=["time", "grid_latitude", "grid_longitude"]).copy()

    scored = compute_weather_risk_vectorized(df)
    scored["hour"] = scored["time"].dt.hour
    scored.to_parquet(HOURLY_RISK_PARQUET, index=False)

    latest_ts = scored["time"].max()
    latest_df = scored[scored["time"] == latest_ts].set_index("grid_id")

    morning_fog = (
        scored[scored["hour"].between(5, 9)]
        .groupby("grid_id")["weather_risk_score"]
        .mean()
        .rename("morning_fog_window_risk")
    )
    evening_peak = (
        scored[scored["hour"].between(17, 21)]
        .groupby("grid_id")["weather_risk_score"]
        .mean()
        .rename("evening_peak_risk")
    )

    profile = (
        scored.groupby(["grid_id", "grid_latitude", "grid_longitude", "region"], as_index=False)
        .agg(
            mean_weather_risk=("weather_risk_score", "mean"),
            p90_weather_risk=("weather_risk_score", lambda s: np.percentile(s, 90)),
            max_weather_risk=("weather_risk_score", "max"),
            fog_hours_pct=("visibility", lambda s: (s < 1000.0).mean() * 100.0),
            rain_hours_pct=("precipitation", lambda s: (s > 0.2).mean() * 100.0),
            mean_temp_c=("temperature_2m", "mean"),
            min_visibility_m=("visibility", "min"),
            max_wind_gust_kmh=("wind_gusts_10m", "max"),
            elevation_m=("elevation_m", "first"),
        )
    )
    profile["morning_fog_window_risk"] = profile["grid_id"].map(morning_fog).round(2)
    profile["evening_peak_risk"] = profile["grid_id"].map(evening_peak).round(2)
    profile["latest_weather_risk"] = profile["grid_id"].map(latest_df["weather_risk_score"]).round(2)
    profile["latest_timestamp"] = latest_ts

    for col in ["mean_weather_risk", "p90_weather_risk", "max_weather_risk", "fog_hours_pct", "rain_hours_pct", "mean_temp_c"]:
        profile[col] = profile[col].round(2)

    profile.to_parquet(GRID_PROFILE_PARQUET, index=False)
    return scored, profile


def select_weather_snapshot(hourly_df: pd.DataFrame, timestamp_arg: str) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Select exact or nearest hourly snapshot across all India grid points."""
    available_times = pd.DatetimeIndex(hourly_df["time"].unique()).sort_values()
    if timestamp_arg.lower() == "latest":
        target_ts = available_times[-1]
    else:
        req = pd.to_datetime(timestamp_arg)
        idx = int(np.argmin(np.abs(available_times - req)))
        target_ts = available_times[idx]

    snap = hourly_df[hourly_df["time"] == target_ts].copy()
    return snap, target_ts


def integrate_onto_road_network(
    hourly_df: pd.DataFrame,
    profile_df: pd.DataFrame,
    nodes_path: Path,
    edges_path: Path,
    road_risk_path: Path,
    output_path: Path,
    timestamp_arg: str = "latest",
) -> dict:
    """Attach IDW-interpolated weather snapshot + seasonal profile onto road segments."""
    nodes = pd.read_parquet(nodes_path, columns=["id", "lat", "lon"])
    nodes["id"] = nodes["id"].astype(int)
    node_lookup = nodes.set_index("id")

    edges = pd.read_parquet(edges_path, columns=["id", "u", "v"])
    edges["u"] = edges["u"].astype(int)
    edges["v"] = edges["v"].astype(int)
    mid_lat = (edges["u"].map(node_lookup["lat"]) + edges["v"].map(node_lookup["lat"])) / 2.0
    mid_lon = (edges["u"].map(node_lookup["lon"]) + edges["v"].map(node_lookup["lon"])) / 2.0

    risk_df = pd.read_csv(road_risk_path, low_memory=False)
    snap, chosen_ts = select_weather_snapshot(hourly_df, timestamp_arg)

    matched = match_roads_to_weather_grid(
        road_lats=mid_lat.to_numpy(),
        road_lons=mid_lon.to_numpy(),
        grid_snapshot_df=snap,
        k=4,
    )

    # Also attach seasonal p90/mean weather risk from the nearest grid's time profile
    prof_lookup = profile_df.set_index("grid_id")
    matched["seasonal_mean_weather_risk"] = matched["matched_grid_id"].map(prof_lookup["mean_weather_risk"])
    matched["seasonal_p90_weather_risk"] = matched["matched_grid_id"].map(prof_lookup["p90_weather_risk"])
    matched["morning_fog_window_risk"] = matched["matched_grid_id"].map(prof_lookup["morning_fog_window_risk"])
    matched["weather_timestamp"] = str(chosen_ts)

    out_df = pd.concat([risk_df.reset_index(drop=True), matched.reset_index(drop=True)], axis=1)

    # Blend 70% static road risk + 30% weather risk (consistent with prototype)
    out_df["integrated_risk_score"] = (
        0.70 * out_df["risk_score"] + 0.30 * out_df["weather_risk_score"]
    ).clip(0.0, 100.0).round(2)

    out_df["integrated_risk_level"] = pd.cut(
        out_df["integrated_risk_score"],
        bins=[-0.01, 30.0, 50.0, 70.0, 100.01],
        labels=["Low", "Medium", "High", "Very High"],
    ).astype(str)

    out_df.to_csv(output_path, index=False)

    unique_grids = (
        out_df[["matched_grid_id", "matched_weather_grid_latitude", "matched_weather_grid_longitude"]]
        .drop_duplicates()
        .to_dict("records")
    )
    return {
        "road_segments": len(out_df),
        "timestamp": str(chosen_ts),
        "unique_nearest_grids": unique_grids,
        "mean_grid_dist_km": round(float(out_df["weather_grid_distance_km"].mean()), 2),
        "mean_weather_risk": round(float(out_df["weather_risk_score"].mean()), 2),
        "mean_seasonal_p90_weather_risk": round(float(out_df["seasonal_p90_weather_risk"].mean()), 2),
        "mean_integrated_risk": round(float(out_df["integrated_risk_score"].mean()), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build India-wide weather risk & integrate with road network.")
    parser.add_argument("--timestamp", default="latest", help="Hourly timestamp (ISO) or 'latest'.")
    parser.add_argument("--nodes", type=Path, default=ROAD_DIR / "shillong_road_nodes.parquet")
    parser.add_argument("--edges", type=Path, default=ROAD_DIR / "shillong_road_edges.parquet")
    parser.add_argument("--risk", type=Path, default=ROAD_DIR / "shillong_road_risk.csv")
    parser.add_argument("--output", type=Path, default=ROAD_DIR / "shillong_weather_integrated_risk_v2.csv")
    args = parser.parse_args()

    print("=" * 70)
    print("SAFEROUTE AI - PHASE 10: WEATHER RISK ENGINE & ROAD INTEGRATION")
    print("=" * 70)

    hourly_df, profile_df = build_hourly_and_profile_tables()
    print(f"Hourly weather risk saved  : {HOURLY_RISK_PARQUET} ({len(hourly_df):,} rows)")
    print(f"Grid risk profile saved    : {GRID_PROFILE_PARQUET} ({len(profile_df)} grids)")

    if args.nodes.exists() and args.edges.exists() and args.risk.exists():
        summary = integrate_onto_road_network(
            hourly_df=hourly_df,
            profile_df=profile_df,
            nodes_path=args.nodes,
            edges_path=args.edges,
            road_risk_path=args.risk,
            output_path=args.output,
            timestamp_arg=args.timestamp,
        )
        print("\nRoad Network Weather Integration Summary:")
        for k, v in summary.items():
            print(f"  {k}: {v}")
        print(f"  output_file: {args.output}")
    else:
        print("Road network files not provided/found; generated nationwide weather risk tables only.")
    print("=" * 70)


if __name__ == "__main__":
    main()
