# SafeRoute AI — Complete Project & Platform Documentation

**An AI-Based India-Wide Road Safety, Accident-Aware, and Weather-Aware Route Recommendation System**  
*IIT Madras Road Safety Project — Technical Implementation & Architecture Reference*

---

## 1. Executive Summary

**SafeRoute AI** is an end-to-end geospatial safety routing platform covering **all of India** (`6.5°N–37.5°N`, `68.0°E–97.5°E`). Unlike conventional navigation apps that optimize solely for shortest distance or fastest travel time, SafeRoute AI evaluates every road segment across three independent hazard dimensions—**static road infrastructure**, **historical crash severity**, and **time-varying meteorological conditions**—to compute and compare three distinct routes between any two points in India:

1. **Shortest Route** — Minimizes total road distance (`length_m`).
2. **Safest Route** — Minimizes cumulative composite road risk (`length_m * (1 + 4.5 * (FinalRisk / 100)^1.5)`).
3. **Balanced Route** — Optimizes travel time moderated by safety exposure (`travel_min * (1 + 1.6 * (FinalRisk / 100))`).

The platform combines a **2.25M+ directed-edge nationwide routing graph** extracted from OpenStreetMap India (`india-261218.osm.pbf`), a **362-point India-land hourly weather grid** (`825,360` hourly records from Open-Meteo), and **59,567 boundary-validated accident records**, served through a **FastAPI** backend and an interactive **React + Tailwind CSS + Leaflet** Mobility Safety Cockpit with synchronized light/dark themes.

---

## 2. What Makes SafeRoute AI Different from Other Projects

Most student/academic routing projects and standard consumer maps fall short in one or more structural ways. SafeRoute AI was engineered specifically to solve those gaps:

| Capability | Typical Student / Standard Map Projects | SafeRoute AI |
| :--- | :--- | :--- |
| **Geographic Scale** | Restricted to a single city or small bounding box (e.g., 10–30 km pilot). | **Nationwide India (`1.26M km` across `1.10M` nodes / `2.25M` directed edges)** spanning all states & UTs, while keeping Shillong's `119,191`-edge street pilot as an analytical baseline. |
| **Routing Engine Architecture** | Uses NetworkX `MultiDiGraph` in Python RAM (crashes above ~200k nodes) or calls external Google/OSRM APIs without custom risk weights. | Uses a **3-pass `pyosmium` topology-contracted extractor** + **SciPy CSR (`scipy.sparse.csgraph.dijkstra`)** running in **~1.0–1.4 seconds per 3-route query** on `16 GB RAM`. |
| **Weather Modeling** | Ignores weather, or snaps all roads to a single point / coarse rectangle (including ocean points). | Uses a **362-point India-land grid** (`1.0°` inside `india_adm0.geojson`), **3D unit-sphere `cKDTree` `k=4` Inverse Distance Weighting (IDW)**, and **7 hazard factors** including **visibility (North India fog)** and **snowfall/freezing (Himalayas)**. |
| **Temporal Dynamic Risk** | Static CSV scores frozen at one timestamp. | Stores `matched_grid_id` per edge so **any of 2,280 hourly timestamps** updates all `2.25M` directed edges in milliseconds via vectorized NumPy indexing. |
| **Data Forensics & Validation** | Blindly trusts Kaggle/Open-Meteo files using coarse lat/lon bounding boxes. | Runs automated **point-in-polygon validation** (removing `431` ocean/foreign points), detects **UK STATS19 `-1` sentinel codes** & **inverted severity (`1=Fatal > 2=Serious > 3=Slight`)**, and openly documents synthetic coordinate provenance. |
| **Frontend UX** | Static HTML export (`folium`) or generic stacked form cards over a tiny map box. | **Full-bleed Mobility Safety Cockpit (`100dvh`)** with frosted-glass floating dock, glowing dual-stroke route comparison, **SVG Risk DNA bars & corridor sparkline**, clickable **Locate** hotspot fly-to, and **keyless OSM Light/Dark cockpit modes**. |
| **Scientific Honesty** | Labels arbitrary heuristic numbers as "AI accident probability". | Explicitly distinguishes the **composite heuristic safety index (`0–100`)** from calibrated ML crash probability, and documents all dataset assumptions transparently. |

---

## 3. System Architecture Overview

```text
+-----------------------------------------------------------------------------------+
|                        DATA PIPELINES (Offline Preprocessing)                     |
+---------------------------------+-------------------------+-----------------------+
| Phase 11: India Road Network    | Phase 10: India Weather | Phase 8 & 9: Crashes  |
| - india-261218.osm.pbf (1.72GB) | - Open-Meteo (362 grids)| - AccidentsBig_final  |
| - 3-pass pyosmium contraction   | - 2,280 hourly steps    | - India ADM0 filter   |
| - 1,106,688 nodes               | - 10 features w/ vis    | - 59,567 valid rows   |
| - 1,385,036 edges (1.26M km)    | - 7-factor risk vector  | - 500m cKDTree snap   |
+----------------+----------------+------------+------------+-----------+-----------+
                 |                             |                        |
                 v                             v                        v
+-----------------------------------------------------------------------------------+
|          Phase 12: Final Integrated Graph (india_routing_graph_integrated.npz)    |
|          FinalRisk = 0.45 * StaticRisk + 0.30 * AccidentRisk + 0.25 * WeatherRisk |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                        Phase 13 & 14: FastAPI Backend (port 8000)                 |
|  - IndiaRoutingService (CSR Dijkstra + largest connected component cKDTree snap)  |
|  - WeatherService (825,360 hourly rows + 13-region profiles + point lookup)       |
|  - AccidentService (59,567 crashes + clusters + top 200 hotspots + nearby search) |
+-----------------------------------------+-----------------------------------------+
                                          | HTTP / JSON (Vite /api proxy)
                                          v
+-----------------------------------------------------------------------------------+
|            Phase 15 & 16: React + Vite + Tailwind + Leaflet Cockpit (port 5173)   |
|  - Full-bleed Leaflet IndiaMap (keyless OSM tiles + Dark Cockpit CSS filter)      |
|  - Floating Left Dock (CityCombobox, presets, swap, timestamp, 3 route cards)     |
|  - Expandable Bottom Drawer (Risk DNA SVG, Weather Telemetry, Hotspot Locate)     |
+-----------------------------------------------------------------------------------+
```

---

## 4. Algorithms Used Across SafeRoute AI

1. **3-Pass Topology Contraction & CSR Graph Builder (`build_india_road_network.py`)**
   - *Pass 1 (`WayRefCollector`):* Scans `906,969` highway ways into sorted `uint64` arrays (`25,069,677` refs), identifying `1,106,689` topological vertices (endpoints + shared intersections).
   - *Pass 2 (`NodeCoordCollector`):* Streams all PBF nodes and matches needed IDs via vectorized `np.searchsorted` into `float32` coordinate arrays.
   - *Pass 3 (`EdgeBuilder`):* Contracts degree-2 shape nodes while summing geodesic Haversine distances ($R_E = 6,371,008.8\text{ m}$), downsampling polylines ($\le 9$ vertices), deduplicating parallel directed edges via `np.lexsort`, and packing `2,253,764` directed edges into Compressed Sparse Row (CSR) `indptr`/`indices` arrays.
2. **Static Road Infrastructure Risk (`build_india_road_network.py`)**
   - $\text{StaticRisk} = \text{clip}(0.35\,\text{RoadType} + 0.25\,\text{Surface} + 0.20\,\text{Lighting} + 0.20\,\text{Speed} + \text{Bridge/Tunnel}, 0, 100)$, with `travel_min = (length_m / 1000) / max(speed_kmh, 5) * 60`.
3. **Point-in-Polygon Validation (`validate_accident_dataset.py`)**
   - Geometric containment against `india_adm0.geojson` (removing `431` non-India coordinates), STATS19 `-1` sentinel cleanup, and inverted severity weighting (`Fatal=5.0, Serious=2.5, Slight=1.0`).
4. **3D Unit-Sphere (ECEF) `cKDTree` & Exponential-Decay Accident Snapping (`integrate_accident_risk.py`)**
   - Projects `(lat, lon)` to 3D unit-sphere coordinates $(\cos\phi\cos\lambda, \cos\phi\sin\lambda, \sin\phi)$ so chord distance maps monotonically to great-circle distance $d_{\text{km}} = 2 R_E \arcsin(\min(d_c/2, 1))$.
   - Snaps crashes within `500 m` across 3 edge anchors (`u`, `mid`, `v`), applies decay $w_d = \exp(-d_m / 250)$, normalizes by $\sqrt{\max(L_{\text{km}}, 0.05)}$, and log-scales via P99 normalization onto `[0, 100]`.
5. **7-Factor Vectorized Weather Risk & $k=4$ Spherical IDW (`weather_risk_engine.py`)**
   - Computes component hazards (`precip_risk`, `visibility_risk` with `humidity >= 95%` mist floor, `wind_risk`, `temp_risk`, `weather_code_risk`) combined as $\max(0.28P + 0.24V + 0.22C + 0.16W + 0.10T,\, 0.72 \max\text{component})$, interpolated onto road midpoints via $k=4$ IDW ($w_i = 1 / \max(d_i, 0.5)^2$).
6. **Composite Risk Fusion & $O(E)$ Dynamic Weather Indexing (`build_final_risk_dataset.py`, `routing_service.py`)**
   - Computes $\text{FinalRisk}(e,t) = \text{clip}(0.45\,\text{Static}(e) + 0.30\,\text{Accident}(e) + 0.25\,\text{Weather}(\text{grid}(e), t), 0, 100)$ via $O(1)$ grid-vector indexing across `2,253,764` edges.
7. **Connected-Component Snapping & Multi-Objective Dijkstra (`routing_service.py`)**
   - Filters to the largest connected component via `scipy.sparse.csgraph.connected_components`, snaps origin/destination with 3D `cKDTree`, and solves `scipy.sparse.csgraph.dijkstra` in Cython ($O((V+E)\log V)$) for:
     - **Shortest:** $\text{length\_m}$
     - **Safest:** $\text{length\_m} \cdot (1 + 4.5 \cdot (\text{FinalRisk}/100)^{1.5})$
     - **Balanced:** $\text{travel\_min} \cdot (1 + 1.6 \cdot (\text{FinalRisk}/100))$

---

## 5. Datasets & Data Engineering Pipelines

### 4.1 Phase 1–7: Shillong Pilot Foundation (Preserved)
Before scaling nationwide, a high-resolution street-level prototype was built for Shillong (`[91.70, 25.50, 91.95, 25.70]`):
- **Road network:** `116,741` nodes, `119,191` edges (`1,583.16 km`), `236,376` directed graph edges ([road_features_report.txt](file:///d:/SafeRouteAi/dataset/road_network/road_features_report.txt)).
- **Anomalies diagnosed:** Missing OSM tags (`99.70%` `maxspeed`, `97.97%` `surface`, `99.97%` `lit`, `97.41%` `oneway`) and identical weather assignment (`(18.0, 92.0)` in the Bay of Bengal) documented in [shillong_dataset_anomaly_report.csv](file:///d:/SafeRouteAi/dataset/road_network/shillong_dataset_anomaly_report.csv).

### 4.2 Phase 8: Accident Dataset Validation
- **Script:** [validate_accident_dataset.py](file:///d:/SafeRouteAi/scripts/validate_accident_dataset.py)
- **Boundary Reference:** [india_adm0.geojson](file:///d:/SafeRouteAi/dataset/boundaries/india_adm0.geojson) (GeoBoundaries India ADM0 polygon)
- **Key Findings ([accident_validation_report.txt](file:///d:/SafeRouteAi/dataset/Accident_india/accident_validation_report.txt)):**
  - **Coordinate Validity:** Out of `59,998` rows in [AccidentsBig_final.csv](file:///d:/SafeRouteAi/dataset/Accident_india/AccidentsBig_final.csv), `59,567` (`99.28%`) lie inside India's land boundary and **`431` (`0.72%`) fall outside India** (`425` outside even a `2 km` coastal buffer—Arabian Sea, Bay of Bengal, Pakistan, Nepal, Tibet/China). Removed rows are logged in [accident_invalid_coordinates_report.csv](file:///d:/SafeRouteAi/dataset/Accident_india/accident_invalid_coordinates_report.csv).
  - **Provenance Audit:** `100.0%` of `Local_Authority_(Highway)` codes (`E09`, `E08`, `E06`, `E10`, `EHE`) and `99.84%` of `LSOA_of_Accident_Location` codes (`E01`, `W01`) belong to **UK DfT STATS19 (2018)**, with UK mph `Speed_limit` (`10–70`) and synthetic Indian city coordinate blocks (`96.91%` in top 20 `0.5°` cells; `0` in Shillong).
  - **Severity Coding ([accident_severity_analysis.csv](file:///d:/SafeRouteAi/dataset/Accident_india/accident_severity_analysis.csv)):** Confirmed inverted STATS19 severity:
    - Code `1` (**Fatal**): `634` (`1.06%`), avg `1.855` casualties, `severity_weight = 5.0`
    - Code `2` (**Serious**): `7,293` (`12.24%`), avg `1.419` casualties, `severity_weight = 2.5`
    - Code `3` (**Slight**): `51,640` (`86.69%`), avg `1.299` casualties, `severity_weight = 1.0`
  - **Sentinel Cleaning ([accident_missing_values_report.csv](file:///d:/SafeRouteAi/dataset/Accident_india/accident_missing_values_report.csv)):** Converted all STATS19 `-1` sentinel missing values across 10 numeric columns (e.g., `2nd_Road_Class`: `19,808`, `Junction_Control`: `19,745`) to proper `NA`, saving [AccidentsBig_validated.csv](file:///d:/SafeRouteAi/dataset/Accident_india/AccidentsBig_validated.csv) (`59,567` rows × `33` cols).
  - **OSM Snapping Benchmark:** On Kadapa (`2,599` accidents vs `21,619` OSM edges), median distance to nearest road is `181.27 m` (`62.64%` ≤ `250 m`), confirming synthetic city-box scatter and motivating a `500 m` exponential-decay snapping radius.

### 4.3 Phase 10: India-Wide Weather System
- **Scripts:** [download_india_weather_v2.py](file:///d:/SafeRouteAi/scripts/download_india_weather_v2.py), [weather_risk_engine.py](file:///d:/SafeRouteAi/scripts/weather_risk_engine.py), [integrate_weather_risk_v2.py](file:///d:/SafeRouteAi/scripts/integrate_weather_risk_v2.py)
- **Why the Previous Pipeline Failed:** [download_india_weather.py](file:///d:/SafeRouteAi/scripts/download_india_weather.py) queried a blind `992`-point rectangle (mostly ocean/foreign) for `365` days × `15` variables without retry/backoff, hitting Open-Meteo's daily weight cap after `110` points (`0` points above `24°N`).
- **New India-Land Grid ([india_weather_grid_362.csv](file:///d:/SafeRouteAi/dataset/weather_india/india_weather_grid_362.csv)):** `362` points at `1.0°` spacing masked to `india_adm0.geojson + 0.45°` coastal/island buffer:
  - `6°–12°N` (Southern India): `31` grids
  - `12°–19°N` (South-Central India): `62` grids
  - `19°–24°N` (Central India): `98` grids
  - `24°–30°N` (Northern India): `125` grids *(previously `0`)*
  - `30°–38°N` (Himalayan / Northern Border): `46` grids *(previously `0`)*
- **Downloaded Dataset ([india_weather_nationwide.parquet](file:///d:/SafeRouteAi/dataset/weather_india/india_weather_nationwide.parquet)):** `362 / 362` points, `825,360` hourly rows (`2026-09-18 00:00` to `2026-12-21 23:00`, `2,280` hours), `10` non-null variables (`temperature_2m`, `relative_humidity_2m`, `precipitation`, `rain`, `showers`, `snowfall`, `weather_code`, `wind_speed_10m`, `wind_gusts_10m`, `visibility`).
- **7-Factor Risk Scoring & Time Profiles:** Vectorized scoring in [weather_risk_engine.py](file:///d:/SafeRouteAi/scripts/weather_risk_engine.py) outputs [india_weather_hourly_risk.parquet](file:///d:/SafeRouteAi/dataset/weather_india/india_weather_hourly_risk.parquet) and 13-region seasonal profiles in [india_weather_grid_risk_profile.parquet](file:///d:/SafeRouteAi/dataset/weather_india/india_weather_grid_risk_profile.parquet) (highlighting **Himalayan / Northern Border** `P90 = 40.33`, `10.01%` fog hours, and **Northeastern India** `P90 = 29.41`).
- **Shillong Verification ([shillong_weather_integrated_risk_v2.csv](file:///d:/SafeRouteAi/dataset/road_network/shillong_weather_integrated_risk_v2.csv)):** Corrected nearest grid from `(18.0, 92.0)` (`840 km` away) to `(25.5, 92.0)` (`6.48–30.17 km` away) with smooth `k=4` IDW variation.

### 4.4 Phase 11: India-Wide Road Network Extraction
- **Script:** [build_india_road_network.py](file:///d:/SafeRouteAi/scripts/build_india_road_network.py)
- **Method:** Streams [india-261218.osm.pbf](file:///d:/SafeRouteAi/dataset/OpenStreetMap/india-261218.osm.pbf) (`1.72 GB`) in 3 memory-lean passes (`< 600 MB` RAM) using `pyosmium`:
  1. Pass 1 (`WayRefCollector`): Scans `906,969` ways (`motorway`, `trunk`, `primary`, `secondary`, `tertiary` + links), finding `25,069,677` needed node IDs and `1,106,689` topological vertices.
  2. Pass 2 (`NodeCoordCollector`): Streams node coordinates into contiguous `float32` NumPy arrays (`25,069,677 / 25,069,677` matched).
  3. Pass 3 (`EdgeBuilder`): Contracts intermediate shape vertices into `1,385,036` topological road edges (`1,264,861.85 km` total) with exact polyline lengths, simplified rendering polylines, highway-class default speeds, and static road risk (`mean = 28.44`).
- **Graph Construction:** Builds a compressed directed CSR graph ([india_routing_graph.npz](file:///d:/SafeRouteAi/dataset/road_network/india_routing_graph.npz)) with `2,253,764` directed edges.

### 4.5 Phase 9 & 12: Accident & Final Risk Integration
- **Accident Mapping ([integrate_accident_risk.py](file:///d:/SafeRouteAi/scripts/integrate_accident_risk.py)):** Snapped `45,962` (`77.16%`) validated crashes within `500 m` across `16,049` Indian road edges (`12,379` ≤ `100 m`, `31,240` ≤ `250 m`).
- **Composite Index ([build_final_risk_dataset.py](file:///d:/SafeRouteAi/scripts/build_final_risk_dataset.py)):**
  $$\text{FinalRisk} = 0.45 \times \text{StaticRisk} + 0.30 \times \text{AccidentRisk} + 0.25 \times \text{WeatherRisk}$$
  *(Explicitly framed as a composite heuristic risk score on `[0, 100]`, not a calibrated statistical crash probability.)*
  - Across `1,385,036` integrated edges: mean `14.51`, max `47.26` (`1,370,665` Low, `14,309` Medium, `62` High).
  - Saved in [india_final_road_risk.parquet](file:///d:/SafeRouteAi/dataset/road_network/india_final_road_risk.parquet) and [india_routing_graph_integrated.npz](file:///d:/SafeRouteAi/dataset/road_network/india_routing_graph_integrated.npz).

---

## 5. Backend Architecture (Phases 13 & 14)

The FastAPI backend ([backend/main.py](file:///d:/SafeRouteAi/backend/main.py)) loads all datasets once at startup via `lifespan`:

| Module | Responsibility |
| :--- | :--- |
| [routing_service.py](file:///d:/SafeRouteAi/backend/services/routing_service.py) | Extracts the largest connected mainland India component (`scipy.sparse.csgraph.connected_components`), builds a 3D-sphere `cKDTree` node snapper, recomputes edge risk for the requested hour, runs `scipy.sparse.csgraph.dijkstra` for `shortest`, `safest`, and `balanced`, and fetches polylines via PyArrow row-group filtering. |
| [weather_service.py](file:///d:/SafeRouteAi/backend/services/weather_service.py) | Indexes `825,360` hourly rows (`362` grids) for instant vector lookup by timestamp, regional hazard aggregation, and nearest-grid point queries. |
| [accident_service.py](file:///d:/SafeRouteAi/backend/services/accident_service.py) | Indexes `59,567` validated crashes in a `cKDTree` for `0.25°` cluster aggregation, top hotspots, and radius search. |
| [cities_catalog.py](file:///d:/SafeRouteAi/backend/services/cities_catalog.py) | Directory of `76` Indian cities and capitals across all states and UTs. |

### REST API Endpoints
- `GET /health` — Service health check.
- `GET /api/dashboard/overview` — Nationwide road, weather, and accident telemetry summary ([dashboard.py](file:///d:/SafeRouteAi/backend/routes/dashboard.py)).
- `GET /api/routes/cities?q=...` — Searchable all-India city catalog ([routing.py](file:///d:/SafeRouteAi/backend/routes/routing.py)).
- `POST /api/routes/calculate` — Computes Shortest, Safest, and Balanced routes with polylines, ETAs, risk DNA breakdowns, and top-risk segments ([route_schemas.py](file:///d:/SafeRouteAi/backend/schemas/route_schemas.py)).
- `GET /api/weather/timestamps`, `/api/weather/grid`, `/api/weather/regions`, `/api/weather/point` ([weather.py](file:///d:/SafeRouteAi/backend/routes/weather.py)).
- `GET /api/accidents/summary`, `/api/accidents/hotspots`, `/api/accidents/clusters`, `/api/accidents/nearby` ([accidents.py](file:///d:/SafeRouteAi/backend/routes/accidents.py)).

---

## 6. Frontend Website Architecture (Phases 15 & 16)

Built with **React 19 + Vite 6 + Tailwind CSS v4 + Leaflet 1.9 + Lucide Icons** ([frontend/](file:///d:/SafeRouteAi/frontend)):

- **Full-Bleed Cockpit Layout ([App.jsx](file:///d:/SafeRouteAi/frontend/src/App.jsx)):** Occupies `100dvh` with a collapsible translucent command dock on the left, floating telemetry & layer controls at top-right, and an expandable bottom analytics drawer.
- **Keyless Adaptive Map ([IndiaMap.jsx](file:///d:/SafeRouteAi/frontend/src/components/IndiaMap.jsx)):** Uses keyless OpenStreetMap tiles (`tile.openstreetmap.org`) with a CSS tile-pane inversion filter (`.map-theme-dark .leaflet-tile-pane`) in [index.css](file:///d:/SafeRouteAi/frontend/src/index.css) so Dark Mode turns the base map into a dark cockpit canvas while keeping dual-stroke glowing route polylines, markers, and weather/accident overlays in full color.
- **Tri-State Theme Engine ([useColorScheme.js](file:///d:/SafeRouteAi/frontend/src/hooks/useColorScheme.js), [index.html](file:///d:/SafeRouteAi/frontend/index.html)):** Supports **System Default**, **Daylight Mode**, and **Night Cockpit** via `<meta name="color-scheme">`, inline FOUC prevention, `localStorage`, and `light-dark()` tokens.
- **Interactive Controls & Visual Analytics:**
  - [CityCombobox.jsx](file:///d:/SafeRouteAi/frontend/src/components/CityCombobox.jsx): Autocomplete city/state picker, origin-destination **Swap**, **Map Pick** click pinning, and collapsible **GPS** coordinate inputs.
  - **5 Quick India Corridors:** `Delhi → Jaipur`, `Mumbai → Pune`, `Guwahati → Shillong`, `Chandigarh → Shimla`, `Bengaluru → Chennai`.
  - [RouteComparison.jsx](file:///d:/SafeRouteAi/frontend/src/components/RouteComparison.jsx): Tri-component Risk DNA bars (`Static`, `Accident`, `Weather`), SVG segment-risk sparkline across the route, and highest-risk highway segments table.
  - [WeatherDashboard.jsx](file:///d:/SafeRouteAi/frontend/src/components/WeatherDashboard.jsx): Origin/destination live meteorological cards, hourly selector, and 13-region India hazard table.
  - [AccidentInsights.jsx](file:///d:/SafeRouteAi/frontend/src/components/AccidentInsights.jsx): Severity KPI strip and top road hotspots table with one-click **Locate** map fly-to.

---

## 7. Verification Results (Phase 17)

### Automated Backend & Routing Verification ([test_backend_e2e.py](file:///d:/SafeRouteAi/scripts/test_backend_e2e.py))
All API endpoints and 5 nationwide corridors passed (`1.01s–1.43s` per 3-route calculation):
- **New Delhi → Jaipur (`1.19s`):** Shortest `258.52 km` (`risk 13.52`) | Safest `258.63 km` (`risk 13.23`) | Balanced `295.87 km` (`185.9 min`)
- **Mumbai → Pune (`1.21s`):** Shortest `139.86 km` (`risk 14.56`) | Safest `140.98 km` (`risk 13.59`) | Balanced `140.85 km` (`105.2 min`)
- **Guwahati → Shillong (`1.43s`):** Shortest `96.88 km` (`risk 12.07`) | Safest `96.88 km` (`risk 12.07`) | Balanced `102.1 km` (`91.1 min`)
- **Bengaluru → Chennai (`1.32s`):** Shortest `322.68 km` (`risk 12.42`) | Safest `322.97 km` (`risk 12.08`) | Balanced `348.0 km` (`263.1 min`)
- **Chandigarh → Shimla (`1.01s`):** Shortest `108.82 km` (`risk 11.95`) | Safest `108.87 km` (`risk 11.92`) | Balanced `112.84 km` (`106.1 min`)

### Frontend Production Build
- `npm.cmd run build` (`vite build`) in [frontend/](file:///d:/SafeRouteAi/frontend) transformed `1,589` modules and built cleanly in `4.48s`.

---

## 8. Why No Supervised Train / Test ML Was Used (Design Justification)

SafeRoute AI uses **deterministic multi-criteria risk scoring + exact Dijkstra graph optimization** rather than a supervised `train / test` ML model:
- **Optimization vs. Classification:** Finding Shortest, Safest, and Balanced paths over `2.25M` edges is solved exactly by Dijkstra's algorithm (`scipy.sparse.csgraph.dijkstra`), which requires no ML training.
- **Temporal Mismatch:** `AccidentsBig_validated.csv` is from `2018`, whereas the downloaded weather window is Sept–Dec `2026`, preventing valid weather-crash label joins.
- **Synthetic Coordinates & Missing Exposure:** `AccidentsBig` maps UK STATS19 attributes onto synthetic Indian city rectangles (`0` in Shillong/South 24 Parganas), and OSM lacks traffic volume (`AADT`) plus ~97% of `maxspeed`/`surface`/`lit` tags—training ML here would learn synthetic artifacts rather than true crash rates.
- **Future ML Upgrade (Phase 18):** With authentic Indian **MoRTH / iRAD** GPS crash data, matched historical weather, and AADT exposure, a spatial-temporal `train / test` split (Poisson/Negative Binomial or XGBoost) can plug directly into `routing_service.py`.

---

## 9. Running & Extending the Project

### Local Launch
Run [start_saferoute.ps1](file:///d:/SafeRouteAi/start_saferoute.ps1) or start manually:
- **Backend API:** `d:\SafeRouteAi\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000` (`http://127.0.0.1:8000/docs`)
- **Frontend UI:** `cd d:\SafeRouteAi\frontend; npm.cmd run dev` (`http://127.0.0.1:5173`)

### Important Operational & Academic Notes
1. **Windows Disk Space Note:** Keep `TEMP`/`TMP` on `D:\SafeRouteAi\temp` (`112 GB` free) when running OSM extraction scripts, as `C:` has limited free space (`~2.3 GB`).
2. **Future ML & Real Data Upgrade Path:**
   - Replace [AccidentsBig_validated.csv](file:///d:/SafeRouteAi/dataset/Accident_india/AccidentsBig_validated.csv) with authentic Indian **MoRTH / iRAD** GPS crash records and re-run [integrate_accident_risk.py](file:///d:/SafeRouteAi/scripts/integrate_accident_risk.py) + [build_final_risk_dataset.py](file:///d:/SafeRouteAi/scripts/build_final_risk_dataset.py).
   - Run [download_india_weather_v2.py](file:///d:/SafeRouteAi/scripts/download_india_weather_v2.py) `--mode archive --resume` after daily Open-Meteo archive quota resets to extend historical weather across full monsoon and summer seasons.
   - Train a calibrated crash-frequency model (e.g., Poisson / XGBoost on authentic crash counts + road + weather features) if probabilistic risk calibration is desired in future Phase 18 work.
