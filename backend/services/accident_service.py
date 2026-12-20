"""Accident history & hotspot query service backed by Phase 8 & 9 datasets."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from scripts.weather_risk_engine import chord_to_km, latlon_to_ecef_unit


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ACCIDENT_CSV = BASE_DIR / "dataset" / "Accident_india" / "AccidentsBig_validated.csv"
HOTSPOTS_CSV = BASE_DIR / "dataset" / "Accident_india" / "accident_hotspots_summary.csv"
SEVERITY_CSV = BASE_DIR / "dataset" / "Accident_india" / "accident_severity_analysis.csv"


class AccidentService:
    """In-memory spatial accident query service for India."""

    def __init__(self) -> None:
        self.acc_df = pd.read_csv(
            ACCIDENT_CSV,
            usecols=[
                "Accident_Index", "latitude", "longitude", "Date", "Time",
                "Accident_Severity", "severity_label", "severity_weight",
                "Number_of_Casualties", "Number_of_Vehicles", "Speed_limit",
                "Urban_or_Rural_Area",
            ],
            low_memory=False,
        )
        self.severity_df = pd.read_csv(SEVERITY_CSV)
        self.hotspots_df = (
            pd.read_csv(HOTSPOTS_CSV) if HOTSPOTS_CSV.exists() else pd.DataFrame()
        )
        self.acc_xyz = latlon_to_ecef_unit(
            self.acc_df["latitude"].to_numpy(dtype=float),
            self.acc_df["longitude"].to_numpy(dtype=float),
        )
        self.tree = cKDTree(self.acc_xyz)

    def get_summary(self) -> dict:
        return {
            "total_validated_accidents": int(len(self.acc_df)),
            "total_casualties": int(self.acc_df["Number_of_Casualties"].sum()),
            "fatal_count": int((self.acc_df["Accident_Severity"] == 1).sum()),
            "serious_count": int((self.acc_df["Accident_Severity"] == 2).sum()),
            "slight_count": int((self.acc_df["Accident_Severity"] == 3).sum()),
            "severity_breakdown": self.severity_df.to_dict("records"),
            "data_note": (
                "Validated India-land records (59,567 rows after removing 431 out-of-India "
                "coordinates); underlying STATS19 schema is a synthetic coordinate proxy."
            ),
        }

    def get_hotspots(self, limit: int = 100) -> list[dict]:
        if self.hotspots_df.empty:
            return []
        df = self.hotspots_df.head(limit).copy()
        df["name"] = df["name"].fillna("Unnamed Road")
        df["ref"] = df["ref"].fillna("")
        return df.to_dict("records")

    def get_clusters(self) -> list[dict]:
        """Aggregate accidents into 0.25-deg heatmap/cluster bubbles across India."""
        temp = self.acc_df.copy()
        temp["lat_c"] = (temp["latitude"] * 4).round() / 4
        temp["lon_c"] = (temp["longitude"] * 4).round() / 4
        grouped = (
            temp.groupby(["lat_c", "lon_c"], as_index=False)
            .agg(
                accident_count=("Accident_Index", "count"),
                fatal_count=("Accident_Severity", lambda s: int((s == 1).sum())),
                serious_count=("Accident_Severity", lambda s: int((s == 2).sum())),
                total_casualties=("Number_of_Casualties", "sum"),
                lat=("latitude", "mean"),
                lon=("longitude", "mean"),
            )
            .sort_values("accident_count", ascending=False)
        )
        return grouped.head(250).round(5).to_dict("records")

    def get_nearby(self, lat: float, lon: float, radius_km: float = 15.0, limit: int = 50) -> dict:
        pt_xyz = latlon_to_ecef_unit(np.array([lat]), np.array([lon]))[0]
        # Convert km radius to Euclidean chord distance on unit sphere
        max_chord = 2.0 * np.sin(radius_km / 6371.0088 / 2.0)
        idxs = self.tree.query_ball_point(pt_xyz, r=max_chord)
        if not idxs:
            return {"count": 0, "fatal": 0, "serious": 0, "slight": 0, "records": []}

        sub = self.acc_df.iloc[idxs].copy()
        sub_xyz = self.acc_xyz[idxs]
        dists = chord_to_km(np.linalg.norm(sub_xyz - pt_xyz, axis=1))
        sub["distance_km"] = np.round(dists, 2)
        sub = sub.sort_values(["Accident_Severity", "distance_km"]).head(limit)
        return {
            "count": len(idxs),
            "fatal": int((self.acc_df.iloc[idxs]["Accident_Severity"] == 1).sum()),
            "serious": int((self.acc_df.iloc[idxs]["Accident_Severity"] == 2).sum()),
            "slight": int((self.acc_df.iloc[idxs]["Accident_Severity"] == 3).sum()),
            "records": sub[[
                "Accident_Index", "latitude", "longitude", "Date", "Time",
                "severity_label", "Number_of_Casualties", "distance_km",
            ]].to_dict("records"),
        }
