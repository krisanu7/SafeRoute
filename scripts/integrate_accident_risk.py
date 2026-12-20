"""Phase 9: India-wide accident risk integration onto the road network.

Maps validated India-land accident records (AccidentsBig_validated.csv)
onto India road segments (india_road_edges.parquet) using 3D unit-sphere
cKDTree matching across edge start/midpoint/end coordinates, computes
distance-decayed accident frequency & severity scores, and saves per-edge
historical accident risk scores (0-100) + mapping diagnostics.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from weather_risk_engine import chord_to_km, latlon_to_ecef_unit


BASE_DIR = Path(__file__).resolve().parent.parent
ACCIDENT_CSV = BASE_DIR / "dataset" / "Accident_india" / "AccidentsBig_validated.csv"
EDGES_PARQUET = BASE_DIR / "dataset" / "road_network" / "india_road_edges.parquet"
OUT_PARQUET = BASE_DIR / "dataset" / "road_network" / "india_road_accident_risk.parquet"
HOTSPOTS_CSV = BASE_DIR / "dataset" / "Accident_india" / "accident_hotspots_summary.csv"
REPORT_TXT = BASE_DIR / "dataset" / "Accident_india" / "accident_road_mapping_report.txt"

MAX_SNAP_METERS = 500.0
DECAY_SCALE_METERS = 250.0


def main() -> None:
    if not ACCIDENT_CSV.exists():
        raise FileNotFoundError(f"Validated accidents missing: {ACCIDENT_CSV}")
    if not EDGES_PARQUET.exists():
        raise FileNotFoundError(f"India edges parquet missing: {EDGES_PARQUET}")

    print("=" * 70)
    print("SAFEROUTE AI - PHASE 9: ACCIDENT RISK INTEGRATION (INDIA-WIDE)")
    print("=" * 70)

    acc = pd.read_csv(ACCIDENT_CSV, low_memory=False)
    edges = pd.read_parquet(
        EDGES_PARQUET,
        columns=["edge_id", "highway", "name", "ref", "length_m", "u_lat", "u_lon", "mid_lat", "mid_lon", "v_lat", "v_lon"],
    )
    print(f"Loaded validated accidents : {len(acc):,}")
    print(f"Loaded India road edges    : {len(edges):,}")

    # Build 3 anchor points per edge (start, midpoint, end) for robust snapping
    n_edges = len(edges)
    anchor_lats = np.concatenate([
        edges["u_lat"].to_numpy(dtype=np.float64),
        edges["mid_lat"].to_numpy(dtype=np.float64),
        edges["v_lat"].to_numpy(dtype=np.float64),
    ])
    anchor_lons = np.concatenate([
        edges["u_lon"].to_numpy(dtype=np.float64),
        edges["mid_lon"].to_numpy(dtype=np.float64),
        edges["v_lon"].to_numpy(dtype=np.float64),
    ])
    anchor_edge_idx = np.tile(np.arange(n_edges, dtype=np.int32), 3)

    road_xyz = latlon_to_ecef_unit(anchor_lats, anchor_lons)
    acc_xyz = latlon_to_ecef_unit(
        acc["latitude"].to_numpy(dtype=np.float64),
        acc["longitude"].to_numpy(dtype=np.float64),
    )

    tree = cKDTree(road_xyz)
    chord_dists, nn_idx = tree.query(acc_xyz, k=1)
    dists_m = chord_to_km(chord_dists) * 1000.0
    matched_edge_pos = anchor_edge_idx[nn_idx]

    acc["snap_distance_m"] = np.round(dists_m, 2)
    acc["matched_edge_id"] = edges["edge_id"].to_numpy()[matched_edge_pos]

    snapped = acc[acc["snap_distance_m"] <= MAX_SNAP_METERS].copy()
    snapped["decay_weight"] = np.exp(-snapped["snap_distance_m"] / DECAY_SCALE_METERS)
    snapped["weighted_severity"] = snapped["severity_weight"] * snapped["decay_weight"]
    snapped["is_fatal"] = (snapped["Accident_Severity"] == 1).astype(int)
    snapped["is_serious"] = (snapped["Accident_Severity"] == 2).astype(int)
    snapped["is_slight"] = (snapped["Accident_Severity"] == 3).astype(int)

    agg = snapped.groupby("matched_edge_id", as_index=False).agg(
        accident_count=("Accident_Index", "count"),
        fatal_count=("is_fatal", "sum"),
        serious_count=("is_serious", "sum"),
        slight_count=("is_slight", "sum"),
        total_casualties=("Number_of_Casualties", "sum"),
        weighted_accident_severity=("weighted_severity", "sum"),
        mean_snap_distance_m=("snap_distance_m", "mean"),
    ).rename(columns={"matched_edge_id": "edge_id"})

    out = edges[["edge_id", "length_m"]].merge(agg, on="edge_id", how="left")
    fill_zero_cols = [
        "accident_count", "fatal_count", "serious_count", "slight_count",
        "total_casualties", "weighted_accident_severity",
    ]
    for col in fill_zero_cols:
        out[col] = out[col].fillna(0)
    out["mean_snap_distance_m"] = out["mean_snap_distance_m"].fillna(np.nan)

    # Length-normalized crash intensity + smooth 0-100 log risk scaling
    length_km = np.maximum(out["length_m"].to_numpy(dtype=float) / 1000.0, 0.05)
    raw_intensity = out["weighted_accident_severity"].to_numpy(dtype=float) / np.sqrt(length_km)

    nonzero = raw_intensity[raw_intensity > 0]
    scale_cap = float(np.percentile(nonzero, 99)) if len(nonzero) > 0 else 1.0
    scale_cap = max(scale_cap, 1.0)
    acc_risk = np.where(
        raw_intensity > 0,
        np.clip(100.0 * np.log1p(raw_intensity) / np.log1p(scale_cap), 0.0, 100.0),
        0.0,
    )
    out["accident_intensity"] = np.round(raw_intensity, 3)
    out["accident_risk_score"] = np.round(acc_risk, 2)
    out["weighted_accident_severity"] = np.round(out["weighted_accident_severity"], 3)
    out["accident_count"] = out["accident_count"].astype(np.int32)
    out["fatal_count"] = out["fatal_count"].astype(np.int32)
    out["serious_count"] = out["serious_count"].astype(np.int32)
    out["slight_count"] = out["slight_count"].astype(np.int32)
    out["total_casualties"] = out["total_casualties"].astype(np.int32)

    out.to_parquet(OUT_PARQUET, index=False)

    # Save top 200 hotspots with road metadata
    hotspots = (
        out[out["accident_count"] > 0]
        .sort_values(["accident_risk_score", "accident_count"], ascending=False)
        .head(200)
        .merge(edges[["edge_id", "highway", "name", "ref", "mid_lat", "mid_lon"]], on="edge_id", how="left")
    )
    hotspots.to_csv(HOTSPOTS_CSV, index=False)

    within_100 = int((dists_m <= 100).sum())
    within_250 = int((dists_m <= 250).sum())
    within_500 = int((dists_m <= 500).sum())
    affected_edges = int((out["accident_count"] > 0).sum())

    lines = [
        "=" * 70,
        "SAFEROUTE AI - PHASE 9: ACCIDENT RISK INTEGRATION REPORT",
        "=" * 70,
        f"Validated Accidents Input     : {len(acc):,}",
        f"India Road Edges              : {len(edges):,}",
        f"Max Snapping Threshold        : {MAX_SNAP_METERS:.0f} m",
        f"Snapped <= 100 m              : {within_100:,} ({within_100 / len(acc) * 100:.2f}%)",
        f"Snapped <= 250 m              : {within_250:,} ({within_250 / len(acc) * 100:.2f}%)",
        f"Snapped <= 500 m (Integrated) : {within_500:,} ({within_500 / len(acc) * 100:.2f}%)",
        f"Road Edges with >=1 Accident  : {affected_edges:,}",
        f"Mean Accident Risk (Affected) : {out.loc[out['accident_count'] > 0, 'accident_risk_score'].mean():.2f}" if affected_edges else "Mean Accident Risk (Affected) : 0.00",
        f"Output Parquet                : {OUT_PARQUET}",
        f"Hotspots Summary CSV          : {HOTSPOTS_CSV}",
        "=" * 70,
    ]
    REPORT_TXT.write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
