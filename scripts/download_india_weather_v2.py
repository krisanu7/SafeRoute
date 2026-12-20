"""Phase 10: India-wide land-grid weather downloader (resumable & quota-aware).

Fixes the incomplete 110-point coverage from download_india_weather.py by:
1. Restricting the 1.0-degree grid to India's actual land boundary + 0.45-deg
   coastal/island buffer (362 points instead of 992 blind bbox points).
2. Covering all regions: South, West, Central, East, Northeast, North, Himalayas.
3. Supporting checkpointed batch downloads with retry/exponential backoff on 429
   rate limits and --resume capability.
4. Fetching 10 key road-safety variables including visibility and snowfall.
"""

import argparse
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from shapely.geometry import Point


BASE_DIR = Path(__file__).resolve().parent.parent
BOUNDARY_FILE = BASE_DIR / "dataset" / "boundaries" / "india_adm0.geojson"
WEATHER_DIR = BASE_DIR / "dataset" / "weather_india"
ANALYSIS_DIR = BASE_DIR / "dataset" / "weather_analysis"
BATCH_DIR = WEATHER_DIR / "batches_v2"

GRID_CSV = WEATHER_DIR / "india_weather_grid_362.csv"
OUTPUT_PARQUET = WEATHER_DIR / "india_weather_nationwide.parquet"
OUTPUT_CSV = WEATHER_DIR / "india_weather_nationwide.csv"

FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"

# 10 variables matches Open-Meteo's baseline variable tier (no extra call multiplier)
HOURLY_FEATURES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "showers",
    "snowfall",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
    "visibility",
]

GRID_SPACING = 1.0
COASTAL_BUFFER_DEG = 0.45
BATCH_SIZE = 10
TIMEZONE = "Asia/Kolkata"


def classify_india_region(lat: float, lon: float) -> str:
    """Assign each grid coordinate to a human-readable Indian region."""
    if lat >= 30.0:
        return "Himalayan / Northern Border"
    if lat >= 24.0:
        if lon >= 88.0:
            return "Northeastern India"
        if lon >= 82.0:
            return "Eastern / Gangetic Plain"
        return "Northern India"
    if lat >= 19.0:
        if lon >= 84.0:
            return "Eastern India"
        if lon <= 74.0:
            return "Western India"
        return "Central India"
    if lat >= 12.0:
        if lon >= 82.0:
            return "Eastern Coast"
        if lon <= 75.5:
            return "Western Coast"
        return "Deccan / South-Central India"
    if lon >= 90.0:
        return "Andaman & Nicobar Islands"
    if lon <= 74.5:
        return "Lakshadweep / Arabian Sea Coast"
    return "Southern India"


def build_india_land_grid(force_rebuild: bool = False) -> pd.DataFrame:
    """Generate 1.0-deg India-land weather grid using India ADM0 + coastal buffer."""
    WEATHER_DIR.mkdir(parents=True, exist_ok=True)
    if GRID_CSV.exists() and not force_rebuild:
        return pd.read_csv(GRID_CSV)

    if not BOUNDARY_FILE.exists():
        raise FileNotFoundError(f"India boundary GeoJSON not found: {BOUNDARY_FILE}")

    india = gpd.read_file(BOUNDARY_FILE)
    india_buf = india.geometry.union_all().buffer(COASTAL_BUFFER_DEG)

    lats = np.round(np.arange(6.5, 37.5 + 1e-9, GRID_SPACING), 2)
    lons = np.round(np.arange(68.0, 97.5 + 1e-9, GRID_SPACING), 2)

    candidates = [(float(lat), float(lon)) for lat in lats for lon in lons]
    pts = gpd.GeoSeries([Point(lon, lat) for lat, lon in candidates], crs="EPSG:4326")
    inside_mask = pts.within(india_buf).values

    rows = []
    grid_id = 1
    for (lat, lon), keep in zip(candidates, inside_mask):
        if not keep:
            continue
        rows.append({
            "grid_id": grid_id,
            "grid_latitude": lat,
            "grid_longitude": lon,
            "region": classify_india_region(lat, lon),
        })
        grid_id += 1

    grid_df = pd.DataFrame(rows)
    grid_df.to_csv(GRID_CSV, index=False)
    return grid_df


def fetch_batch_with_retry(
    batch_df: pd.DataFrame,
    mode: str,
    past_days: int,
    forecast_days: int,
    start_date: str | None,
    end_date: str | None,
    max_retries: int = 4,
) -> list[dict]:
    """Call Open-Meteo API for a batch of grid points with exponential backoff."""
    lat_str = ",".join(batch_df["grid_latitude"].astype(str).tolist())
    lon_str = ",".join(batch_df["grid_longitude"].astype(str).tolist())

    if mode == "recent":
        url = FORECAST_API_URL
        params = {
            "latitude": lat_str,
            "longitude": lon_str,
            "hourly": ",".join(HOURLY_FEATURES),
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": TIMEZONE,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
        }
    else:
        url = ARCHIVE_API_URL
        params = {
            "latitude": lat_str,
            "longitude": lon_str,
            "hourly": ",".join(HOURLY_FEATURES),
            "start_date": start_date,
            "end_date": end_date,
            "timezone": TIMEZONE,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
        }

    for attempt in range(1, max_retries + 1):
        resp = requests.get(url, params=params, timeout=120)
        if resp.status_code == 200:
            payload = resp.json()
            return [payload] if isinstance(payload, dict) else payload

        if resp.status_code == 429:
            body = resp.text.lower()
            if "daily api request limit exceeded" in body:
                raise RuntimeError(f"Open-Meteo daily quota exceeded: {resp.text}")
            wait_s = min(60, 5 * (2 ** (attempt - 1)))
            print(f"  Rate-limited (429), backing off {wait_s}s (attempt {attempt}/{max_retries})...")
            time.sleep(wait_s)
            continue

        if resp.status_code >= 500:
            wait_s = 3 * attempt
            print(f"  Server error {resp.status_code}, retrying in {wait_s}s...")
            time.sleep(wait_s)
            continue

        resp.raise_for_status()

    raise RuntimeError(f"Failed after {max_retries} attempts: {resp.status_code} {resp.text[:200]}")


def responses_to_dataframe(responses: list[dict], batch_df: pd.DataFrame) -> pd.DataFrame:
    """Convert Open-Meteo multi-location JSON list into a tidy DataFrame."""
    frames = []
    for idx, item in enumerate(responses):
        hourly = item.get("hourly")
        if not hourly:
            continue
        df = pd.DataFrame(hourly)
        meta = batch_df.iloc[idx]
        df["grid_id"] = int(meta["grid_id"])
        df["grid_latitude"] = float(meta["grid_latitude"])
        df["grid_longitude"] = float(meta["grid_longitude"])
        df["region"] = str(meta["region"])
        df["api_latitude"] = float(item.get("latitude", meta["grid_latitude"]))
        df["api_longitude"] = float(item.get("longitude", meta["grid_longitude"]))
        df["elevation_m"] = float(item.get("elevation", np.nan))
        frames.append(df)

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def merge_and_verify(grid_df: pd.DataFrame, write_csv: bool = False) -> pd.DataFrame:
    """Combine all batch parquet files, deduplicate, save outputs, and write coverage stats."""
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    batch_files = sorted(BATCH_DIR.glob("batch_*.parquet"))
    if not batch_files:
        raise RuntimeError("No downloaded batch files found to merge.")

    df = pd.concat([pd.read_parquet(p) for p in batch_files], ignore_index=True)
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    df = df.dropna(subset=["time", "grid_latitude", "grid_longitude"])
    df = df.drop_duplicates(subset=["time", "grid_latitude", "grid_longitude"]).sort_values(
        ["grid_id", "time"]
    ).reset_index(drop=True)

    df.to_parquet(OUTPUT_PARQUET, index=False)
    if write_csv:
        df.to_csv(OUTPUT_CSV, index=False)

    # Verify nationwide latitude-band and regional coverage
    unique_pts = df[["grid_id", "grid_latitude", "grid_longitude", "region"]].drop_duplicates()
    bands = [
        ("Southern India", 6.0, 12.0),
        ("South-Central India", 12.0, 19.0),
        ("Central India", 19.0, 24.0),
        ("Northern India", 24.0, 30.0),
        ("Himalayan / Northern Border Region", 30.0, 38.0),
    ]
    band_rows = []
    for name, lo, hi in bands:
        cnt = int(((unique_pts["grid_latitude"] >= lo) & (unique_pts["grid_latitude"] < hi)).sum())
        band_rows.append({
            "latitude_band": name,
            "minimum_latitude": lo,
            "maximum_latitude": hi,
            "weather_grid_points": cnt,
        })
    band_df = pd.DataFrame(band_rows)
    band_df.to_csv(ANALYSIS_DIR / "india_weather_v2_latitude_band_coverage.csv", index=False)

    reg_df = (
        unique_pts.groupby("region")
        .size()
        .reset_index(name="weather_grid_points")
        .sort_values("weather_grid_points", ascending=False)
    )
    reg_df.to_csv(ANALYSIS_DIR / "india_weather_v2_regional_coverage.csv", index=False)

    report_lines = [
        "=" * 70,
        "SAFEROUTE AI - PHASE 10: INDIA-WIDE WEATHER COVERAGE REPORT",
        "=" * 70,
        f"Planned India Land Grid Points : {len(grid_df)}",
        f"Downloaded Grid Points         : {len(unique_pts)}",
        f"Total Hourly Rows              : {len(df):,}",
        f"Time Range                     : {df['time'].min()} to {df['time'].max()}",
        f"Unique Hourly Timestamps       : {df['time'].nunique():,}",
        f"Output Parquet                 : {OUTPUT_PARQUET}",
        "",
        "Latitude Band Coverage:",
        band_df.to_string(index=False),
        "",
        "Regional Coverage:",
        reg_df.to_string(index=False),
        "=" * 70,
    ]
    (ANALYSIS_DIR / "india_weather_v2_coverage_report.txt").write_text(
        "\n".join(report_lines), encoding="utf-8"
    )
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Download India-wide weather grid from Open-Meteo.")
    parser.add_argument("--mode", choices=["recent", "archive"], default="recent")
    parser.add_argument("--past-days", type=int, default=92)
    parser.add_argument("--forecast-days", type=int, default=3)
    parser.add_argument("--start-date", type=str, default="2026-01-01")
    parser.add_argument("--end-date", type=str, default="2026-12-18")
    parser.add_argument("--resume", action="store_true", help="Skip already-downloaded batches.")
    parser.add_argument("--write-csv", action="store_true", help="Also export CSV alongside Parquet.")
    args = parser.parse_args()

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    grid_df = build_india_land_grid()
    batches = [grid_df.iloc[i:i + BATCH_SIZE] for i in range(0, len(grid_df), BATCH_SIZE)]

    print("=" * 70)
    print("SAFEROUTE AI - PHASE 10: INDIA-WIDE WEATHER DOWNLOADER")
    print("=" * 70)
    print(f"Mode           : {args.mode}")
    print(f"Grid Points    : {len(grid_df)} (1.0-deg India land + 0.45-deg buffer)")
    print(f"Total Batches  : {len(batches)} (batch size {BATCH_SIZE})")

    for b_idx, batch_df in enumerate(batches, start=1):
        batch_path = BATCH_DIR / f"batch_{b_idx:03d}.parquet"
        if args.resume and batch_path.exists():
            continue

        print(f"[{b_idx}/{len(batches)}] Downloading {len(batch_df)} grid points...")
        responses = fetch_batch_with_retry(
            batch_df=batch_df,
            mode=args.mode,
            past_days=args.past_days,
            forecast_days=args.forecast_days,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        df_batch = responses_to_dataframe(responses, batch_df)
        if not df_batch.empty:
            df_batch.to_parquet(batch_path, index=False)
            print(f"  Saved {len(df_batch):,} rows -> {batch_path.name}")
        time.sleep(0.5)

    merged_df = merge_and_verify(grid_df, write_csv=args.write_csv)
    print("\nNationwide weather merge complete!")
    print(f"  Downloaded Grid Points : {merged_df['grid_id'].nunique()} / {len(grid_df)}")
    print(f"  Total Hourly Rows      : {len(merged_df):,}")
    print(f"  Saved Parquet          : {OUTPUT_PARQUET}")
    print("=" * 70)


if __name__ == "__main__":
    main()
