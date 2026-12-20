"""Phase 17: End-to-end backend & India-wide routing verification suite."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.main import app


def main() -> None:
    print("=" * 70)
    print("SAFEROUTE AI - PHASE 17: END-TO-END API & ROUTING VERIFICATION")
    print("=" * 70)

    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["status"] == "ok", r.text
        print("[PASS] /health")

        r = client.get("/api/dashboard/overview")
        assert r.status_code == 200, r.text
        ov = r.json()
        print(
            f"[PASS] /api/dashboard/overview | edges={ov['road_network']['directed_edges']:,} | "
            f"weather_grids={ov['weather']['grid_points']} | crashes={ov['accidents']['total_validated_accidents']:,}"
        )

        r = client.get("/api/routes/cities?q=Shillong")
        assert r.status_code == 200 and r.json()["count"] >= 1
        print("[PASS] /api/routes/cities")

        for place_q in ["Baruipur railway station", "Kavi Subhash metro", "Garia metro"]:
            gr = client.get("/api/routes/geocode", params={"q": place_q})
            assert gr.status_code == 200 and gr.json()["count"] >= 1, f"geocode failed for {place_q}: {gr.text}"
            top_lbl = gr.json()["results"][0]["label"]
            print(f"[PASS] /api/routes/geocode ({place_q}) -> {top_lbl}")

        rev = client.get("/api/routes/reverse", params={"lat": 22.3661, "lon": 88.4314})
        assert rev.status_code == 200 and "label" in rev.json()
        print(f"[PASS] /api/routes/reverse -> {rev.json()['label']}")

        r = client.get("/api/weather/grid?timestamp=latest")
        assert r.status_code == 200 and r.json()["grid_count"] == 362
        print(f"[PASS] /api/weather/grid (362 grids @ {r.json()['timestamp']})")

        r = client.get("/api/weather/point?lat=25.5788&lon=91.8933")
        assert r.status_code == 200
        wp = r.json()
        assert 24.0 <= wp["grid_latitude"] <= 27.0, f"Unexpected Shillong grid: {wp}"
        print(f"[PASS] /api/weather/point (Shillong matched to {wp['grid_latitude']}, {wp['grid_longitude']})")

        r = client.get("/api/accidents/summary")
        assert r.status_code == 200 and r.json()["total_validated_accidents"] == 59567
        print("[PASS] /api/accidents/summary")

        r = client.get("/api/accidents/hotspots?limit=10")
        assert r.status_code == 200 and len(r.json()["hotspots"]) > 0
        print("[PASS] /api/accidents/hotspots")

        corridors = [
            ("New Delhi -> Jaipur", (28.6139, 77.2090), (26.9124, 75.7873)),
            ("Mumbai -> Pune", (19.0760, 72.8777), (18.5204, 73.8567)),
            ("Guwahati -> Shillong", (26.1445, 91.7362), (25.5788, 91.8933)),
            ("Bengaluru -> Chennai", (12.9716, 77.5946), (13.0827, 80.2707)),
            ("Chandigarh -> Shimla", (30.7333, 76.7794), (31.1048, 77.1734)),
            ("Baruipur -> Kavi Subhash", (22.3661, 88.4314), (22.4722, 88.3979)),
        ]

        for name, (olat, olon), (dlat, dlon) in corridors:
            t0 = time.time()
            resp = client.post(
                "/api/routes/calculate",
                json={
                    "origin": {"lat": olat, "lon": olon, "label": name.split(" -> ")[0]},
                    "destination": {"lat": dlat, "lon": dlon, "label": name.split(" -> ")[1]},
                    "timestamp": "latest",
                    "use_dynamic_weather": True,
                    "use_accident_risk": True,
                },
            )
            dt = time.time() - t0
            assert resp.status_code == 200, f"{name} failed: {resp.text}"
            data = resp.json()
            by_type = {rt["route_type"]: rt for rt in data["routes"]}
            assert len(by_type["shortest"]["coordinates"]) >= 2
            assert by_type["safest"]["risk_breakdown"]["final_risk"] <= by_type["shortest"]["risk_breakdown"]["final_risk"] + 1e-6
            print(
                f"[PASS] {name:<24} ({dt:.2f}s) | "
                f"Shortest: {by_type['shortest']['distance_km']} km (risk {by_type['shortest']['risk_breakdown']['final_risk']}) | "
                f"Safest: {by_type['safest']['distance_km']} km (risk {by_type['safest']['risk_breakdown']['final_risk']}) | "
                f"Balanced: {by_type['balanced']['distance_km']} km ({by_type['balanced']['travel_time_min']} min)"
            )

    print("=" * 70)
    print("ALL PHASE 17 CHECKS PASSED!")
    print("=" * 70)


if __name__ == "__main__":
    main()
