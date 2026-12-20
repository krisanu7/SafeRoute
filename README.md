# SafeRoute AI — India-Wide Road Safety & Weather-Aware Route Recommendation System

**IIT Madras Road Safety Project**  
An end-to-end geospatial routing platform covering **all of India** (`1,264,861.85 km` across `1,106,688` topological road nodes and `2,253,764` directed edges), integrating OpenStreetMap road infrastructure, `362`-point India-land Open-Meteo hourly weather hazards (`825,360` rows), and `59,567` boundary-validated accident records.

## Key Features
- **Three Route Modes:** Shortest Distance, Safest Route (lowest cumulative risk), and Balanced Route (highway + safety).
- **Dynamic Hourly Weather Risk:** Evaluates rainfall, snowfall/freezing, wind speed/gusts, temperature, visibility (fog), and WMO codes across `362` India-land grid points using 3D unit-sphere `cKDTree` `k=4` IDW interpolation.
- **Full-Bleed Mobility Cockpit UI:** React + Vite + Tailwind CSS + Leaflet with adaptive Light/Dark modes, live Current Location (with `Save Pin` fallback), Google-Maps-style Indian place/station/metro search (`/api/routes/geocode`), direct `Lat/Lon` coordinate parsing, SVG Risk DNA charts, and hotspot locate fly-to.

## Project Structure
- `backend/` — FastAPI server, CSR Dijkstra routing engine (`scipy.sparse.csgraph`), weather & accident services.
- `frontend/` — React + Vite + Tailwind + Leaflet web application.
- `scripts/` — Data engineering, validation, weather downloading, OSM extraction, PDF generation, and E2E tests.
- `dataset/` — Boundary polygons, `362`-grid weather parquets, validated accident reports, and integrated CSR graph.
- `SafeRoute_AI_Documentation.md` & `SafeRoute_AI_Documentation_v2.pdf` — Complete technical & algorithm documentation.

## Large Dataset Regeneration (Excluded from GitHub >100 MB Limit)
`india-261218.osm.pbf` (`1.64 GB`) and large regenerable road-network intermediates (`india_road_edges.parquet`, `177.6 MB`, etc.) are excluded by `.gitignore`. To rebuild the full road network locally:
1. Place India OSM `.osm.pbf` (from Geofabrik) in `dataset/OpenStreetMap/india-261218.osm.pbf`.
2. Run:
   ```powershell
   python scripts/build_india_road_network.py
   python scripts/integrate_accident_risk.py
   python scripts/build_final_risk_dataset.py
   ```

## Local Setup & Run
```powershell
# Backend (Python 3.13)
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
.\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000

# Frontend (Node.js 22+)
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173` (API docs at `http://127.0.0.1:8000/docs`).
