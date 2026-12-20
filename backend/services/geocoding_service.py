"""All-India place, railway station, metro, and landmark geocoding service."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import requests

from backend.services.cities_catalog import INDIA_CITIES


HEADERS = {"User-Agent": "SafeRouteAI/1.0 (IIT-Madras-Road-Safety-Project)"}
INDIA_BBOX = (68.0, 6.0, 98.0, 38.0)  # min_lon, min_lat, max_lon, max_lat


def _in_india(lat: float, lon: float) -> bool:
    return 6.0 <= lat <= 38.0 and 68.0 <= lon <= 98.0


def _query_photon(q: str) -> list[dict]:
    try:
        resp = requests.get(
            "https://photon.komoot.io/api/",
            params={
                "q": q,
                "lat": 22.5,
                "lon": 80.5,
                "limit": 8,
                "bbox": ",".join(map(str, INDIA_BBOX)),
            },
            headers=HEADERS,
            timeout=5,
        )
        if not resp.ok:
            return []
        results = []
        for feat in resp.json().get("features", []):
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [])
            if len(coords) < 2:
                continue
            lon, lat = float(coords[0]), float(coords[1])
            country = str(props.get("country", "")).lower()
            if not _in_india(lat, lon) or (country and "india" not in country):
                continue
            name = props.get("name") or props.get("street") or props.get("city") or q
            parts = [
                p for p in [
                    props.get("city") or props.get("town") or props.get("county"),
                    props.get("state"),
                ]
                if p and p != name
            ]
            label = f"{name}, {', '.join(parts)}" if parts else name
            results.append({
                "name": name,
                "state": props.get("state") or props.get("city") or "India",
                "label": label,
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "kind": props.get("osm_value") or props.get("type") or "place",
                "source": "osm",
            })
        return results
    except Exception:
        return []


def _query_nominatim(q: str) -> list[dict]:
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": q,
                "countrycodes": "in",
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 6,
            },
            headers=HEADERS,
            timeout=6,
        )
        if not resp.ok:
            return []
        results = []
        for item in resp.json():
            lat = float(item["lat"])
            lon = float(item["lon"])
            if not _in_india(lat, lon):
                continue
            addr = item.get("address", {})
            raw_display = item.get("display_name", "")
            short_name = item.get("name") or raw_display.split(",")[0].strip()
            state = addr.get("state") or addr.get("state_district") or "India"
            city = addr.get("city") or addr.get("town") or addr.get("suburb") or addr.get("county")
            parts = [p for p in [city, state] if p and p != short_name]
            label = f"{short_name}, {', '.join(parts)}" if parts else raw_display[:70]
            results.append({
                "name": short_name,
                "state": state,
                "label": label,
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "kind": item.get("type") or item.get("class") or "place",
                "source": "nominatim",
            })
        return results
    except Exception:
        return []


@lru_cache(maxsize=512)
def search_india_places(query: str) -> list[dict]:
    """Search local Indian cities plus live OSM Photon & Nominatim landmarks."""
    q = query.strip()
    if len(q) < 2:
        return [
            {**c, "label": f"{c['name']}, {c['state']}", "kind": "city", "source": "catalog"}
            for c in INDIA_CITIES[:12]
        ]

    q_lower = q.lower()
    local_matches = [
        {**c, "label": f"{c['name']}, {c['state']}", "kind": "city", "source": "catalog"}
        for c in INDIA_CITIES
        if q_lower in c["name"].lower() or q_lower in c["state"].lower()
    ][:6]

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_nom = pool.submit(_query_nominatim, q)
        f_pho = pool.submit(_query_photon, q)
        nom_res = f_nom.result()
        pho_res = f_pho.result()

    # Merge & deduplicate results within ~0.004 deg (~400m)
    merged: list[dict] = []
    for item in [*local_matches, *nom_res, *pho_res]:
        duplicate = False
        for existing in merged:
            if (
                abs(existing["lat"] - item["lat"]) < 0.004
                and abs(existing["lon"] - item["lon"]) < 0.004
                and existing["name"].lower() == item["name"].lower()
            ):
                duplicate = True
                break
        if not duplicate:
            merged.append(item)
        if len(merged) >= 12:
            break

    return merged


@lru_cache(maxsize=256)
def reverse_geocode_india(lat: float, lon: float) -> dict:
    """Resolve coordinates to a friendly Indian locality name when online."""
    lat_r, lon_r = round(lat, 4), round(lon, 4)
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat_r, "lon": lon_r, "format": "jsonv2", "zoom": 14},
            headers=HEADERS,
            timeout=5,
        )
        if resp.ok:
            data = resp.json()
            addr = data.get("address", {})
            primary = (
                data.get("name")
                or addr.get("suburb")
                or addr.get("town")
                or addr.get("city")
                or addr.get("village")
                or addr.get("county")
            )
            state = addr.get("state") or "India"
            if primary:
                return {"label": f"{primary}, {state}", "lat": lat, "lon": lon}
    except Exception:
        pass
    return {"label": f"Current Location ({lat:.4f}, {lon:.4f})", "lat": lat, "lon": lon}
