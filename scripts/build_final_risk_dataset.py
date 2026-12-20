"""Phase 12: Final India-wide risk integration (Static + Accident + Weather).

Combines:
  1. Static Road Risk (Phase 11: india_road_edges.parquet)
  2. Accident History Risk (Phase 9: india_road_accident_risk.parquet)
  3. Dynamic & Seasonal Weather Risk (Phase 10: india_weather_hourly_risk.parquet
     and india_weather_grid_risk_profile.parquet)

Saves:
  - dataset/road_network/india_final_road_risk.parquet
  - dataset/road_network/india_routing_graph_integrated.npz
  - dataset/road_network/india_final_risk_report.txt

Note: FinalRisk is a transparent composite risk index (0-100), not a calibrated
accident probability.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from weather_risk_engine import match_roads_to_weather_grid


BASE_DIR = Path(__file__).resolve().parent.parent
ROAD_DIR = BASE_DIR / "dataset" / "road_network"
WEATHER_DIR = BASE_DIR / "dataset" / "weather_india"

EDGES_PARQUET = ROAD_DIR / "india_road_edges.parquet"
ACC_RISK_PARQUET = ROAD_DIR / "india_road_accident_risk.parquet"
HOURLY_WEATHER_PARQUET = WEATHER_DIR / "india_weather_hourly_risk.parquet"
GRID_PROFILE_PARQUET = WEATHER_DIR / "india_weather_grid_risk_profile.parquet"
GRAPH_IN_NPZ = ROAD_DIR / "india_routing_graph.npz"

FINAL_RISK_PARQUET = ROAD_DIR / "india_final_road_risk.parquet"
GRAPH_OUT_NPZ = ROAD_DIR / "india_routing_graph_integrated.npz"
REPORT_TXT = ROAD_DIR / "india_final_risk_report.txt"

W_STATIC = 0.45
W_ACCIDENT = 0.30
W_WEATHER = 0.25


def main() -> None:
    print("=" * 70)
    print("SAFEROUTE AI - PHASE 12: FINAL INDIA-WIDE RISK INTEGRATION")
    print("=" * 70)

    edges = pd.read_parquet(
        EDGES_PARQUET,
        columns=[
            "edge_id", "osm_way_id", "u", "v", "highway", "name", "ref",
            "length_m", "maxspeed_kmh", "mid_lat", "mid_lon", "static_risk_score",
        ],
    )
    acc = pd.read_parquet(
        ACC_RISK_PARQUET,
        columns=[
            "edge_id", "accident_count", "fatal_count", "serious_count",
            "slight_count", "total_casualties", "accident_risk_score",
        ],
    )
    hourly_w = pd.read_parquet(HOURLY_WEATHER_PARQUET)
    grid_prof = pd.read_parquet(GRID_PROFILE_PARQUET)

    latest_ts = pd.to_datetime(hourly_w["time"]).max()
    snap = hourly_w[pd.to_datetime(hourly_w["time"]) == latest_ts].copy()

    print(f"Edges loaded         : {len(edges):,}")
    print(f"Weather snapshot ts  : {latest_ts}")

    matched_w = match_roads_to_weather_grid(
        road_lats=edges["mid_lat"].to_numpy(),
        road_lons=edges["mid_lon"].to_numpy(),
        grid_snapshot_df=snap,
        k=4,
    )

    prof_lookup = grid_prof.set_index("grid_id")
    matched_w["seasonal_mean_weather_risk"] = matched_w["matched_grid_id"].map(prof_lookup["mean_weather_risk"])
    matched_w["seasonal_p90_weather_risk"] = matched_w["matched_grid_id"].map(prof_lookup["p90_weather_risk"])

    df = edges.merge(acc, on="edge_id", how="left")
    df["accident_count"] = df["accident_count"].fillna(0).astype(np.int32)
    df["fatal_count"] = df["fatal_count"].fillna(0).astype(np.int32)
    df["serious_count"] = df["serious_count"].fillna(0).astype(np.int32)
    df["slight_count"] = df["slight_count"].fillna(0).astype(np.int32)
    df["total_casualties"] = df["total_casualties"].fillna(0).astype(np.int32)
    df["accident_risk_score"] = df["accident_risk_score"].fillna(0.0).astype(np.float32)

    df["matched_grid_id"] = matched_w["matched_grid_id"].to_numpy(dtype=np.int32)
    df["matched_weather_region"] = matched_w["matched_weather_region"].astype(str).to_numpy()
    df["weather_grid_distance_km"] = matched_w["weather_grid_distance_km"].to_numpy(dtype=np.float32)
    df["latest_weather_risk_score"] = matched_w["weather_risk_score"].to_numpy(dtype=np.float32)
    df["seasonal_mean_weather_risk"] = matched_w["seasonal_mean_weather_risk"].to_numpy(dtype=np.float32)
    df["seasonal_p90_weather_risk"] = matched_w["seasonal_p90_weather_risk"].to_numpy(dtype=np.float32)
    df["latest_temperature_2m"] = matched_w["temperature_2m"].to_numpy(dtype=np.float32)
    df["latest_visibility_m"] = matched_w["visibility"].to_numpy(dtype=np.float32)
    df["latest_precipitation_mm"] = matched_w["precipitation"].to_numpy(dtype=np.float32)
    df["latest_wind_speed_kmh"] = matched_w["wind_speed_10m"].to_numpy(dtype=np.float32)

    # Baseline composite risk uses seasonal_mean_weather_risk for static planning,
    # and dynamic_final_risk uses latest_weather_risk_score (recomputable at any timestamp).
    df["baseline_final_risk_score"] = np.clip(
        W_STATIC * df["static_risk_score"]
        + W_ACCIDENT * df["accident_risk_score"]
        + W_WEATHER * df["seasonal_mean_weather_risk"],
        0.0,
        100.0,
    ).round(2)

    df["final_risk_score"] = np.clip(
        W_STATIC * df["static_risk_score"]
        + W_ACCIDENT * df["accident_risk_score"]
        + W_WEATHER * df["latest_weather_risk_score"],
        0.0,
        100.0,
    ).round(2)

    df["final_risk_level"] = pd.cut(
        df["final_risk_score"],
        bins=[-0.01, 25.0, 45.0, 65.0, 100.01],
        labels=["Low", "Medium", "High", "Very High"],
    ).astype(str)

    df.to_parquet(FINAL_RISK_PARQUET, index=False)

    # Align integrated arrays onto CSR routing graph edges
    g = np.load(GRAPH_IN_NPZ)
    g_edge_id = g["edge_id"]
    edge_lookup = df.set_index("edge_id")
    # edge_id in df starts at 1..N; align cleanly via reindex
    aligned = edge_lookup.reindex(g_edge_id)

    np.savez_compressed(
        GRAPH_OUT_NPZ,
        node_osm_id=g["node_osm_id"],
        node_lat=g["node_lat"],
        node_lon=g["node_lon"],
        indptr=g["indptr"],
        indices=g["indices"],
        edge_id=g_edge_id,
        length_m=g["length_m"],
        travel_min=g["travel_min"],
        static_risk=aligned["static_risk_score"].to_numpy(dtype=np.float32),
        accident_risk=aligned["accident_risk_score"].to_numpy(dtype=np.float32),
        weather_risk=aligned["latest_weather_risk_score"].to_numpy(dtype=np.float32),
        seasonal_weather_risk=aligned["seasonal_mean_weather_risk"].to_numpy(dtype=np.float32),
        final_risk=aligned["final_risk_score"].to_numpy(dtype=np.float32),
        matched_grid_id=aligned["matched_grid_id"].to_numpy(dtype=np.int16),
        is_reversed=g["is_reversed"],
    )

    dist_levels = df["final_risk_level"].value_counts()
    lines = [
        "=" * 70,
        "SAFEROUTE AI - PHASE 12: FINAL RISK INTEGRATION REPORT",
        "=" * 70,
        f"Formula: FinalRisk = {W_STATIC}*Static + {W_ACCIDENT}*Accident + {W_WEATHER}*Weather",
        f"Total Integrated Edges     : {len(df):,}",
        f"Latest Weather Timestamp   : {latest_ts}",
        f"Mean Static Risk           : {df['static_risk_score'].mean():.2f}",
        f"Mean Accident Risk (All)   : {df['accident_risk_score'].mean():.2f}",
        f"Mean Latest Weather Risk   : {df['latest_weather_risk_score'].mean():.2f}",
        f"Mean Seasonal Weather Risk : {df['seasonal_mean_weather_risk'].mean():.2f}",
        f"Mean Final Risk Score      : {df['final_risk_score'].mean():.2f}",
        f"Max Final Risk Score       : {df['final_risk_score'].max():.2f}",
        "",
        "Final Risk Level Distribution:",
        dist_levels.to_string(),
        "",
        f"Final Risk Parquet : {FINAL_RISK_PARQUET}",
        f"Routing Graph NPZ  : {GRAPH_OUT_NPZ}",
        "=" * 70,
    ]
    REPORT_TXT.write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
