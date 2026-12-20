"""Generate publication-grade PDF documentation for SafeRoute AI."""

from __future__ import annotations

import subprocess
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
HTML_OUT = BASE_DIR / "temp" / "SafeRoute_AI_Documentation.html"
PDF_OUT = BASE_DIR / "SafeRoute_AI_Documentation.pdf"

EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>SafeRoute AI — Technical Implementation &amp; Algorithm Documentation</title>
<style>
  @page {
    size: A4;
    margin: 16mm 15mm 18mm 15mm;
  }
  * { box-sizing: border-box; }
  body {
    font-family: "Segoe UI", Inter, Roboto, Arial, sans-serif;
    color: #0f172a;
    font-size: 10pt;
    line-height: 1.52;
    margin: 0;
  }
  .cover {
    background: linear-gradient(135deg, #0b1120 0%, #0c4a6e 55%, #065f46 100%);
    color: #f8fafc;
    padding: 28px 30px;
    border-radius: 12px;
    margin-bottom: 18px;
  }
  .cover .tag {
    display: inline-block;
    background: rgba(56, 189, 248, 0.2);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #bae6fd;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 3px 10px;
    border-radius: 999px;
    margin-bottom: 10px;
  }
  .cover h1 {
    font-size: 22pt;
    margin: 0 0 6px 0;
    letter-spacing: -0.02em;
  }
  .cover p {
    margin: 0;
    color: #cbd5e1;
    font-size: 10.5pt;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 14px 0 18px 0;
  }
  .kpi {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 10px 12px;
  }
  .kpi .lbl { font-size: 8pt; color: #475569; text-transform: uppercase; font-weight: 600; }
  .kpi .val { font-size: 14pt; font-weight: 800; color: #0f172a; margin-top: 2px; }
  .kpi .sub { font-size: 7.8pt; color: #64748b; }

  h2 {
    font-size: 13.5pt;
    color: #0c4a6e;
    border-bottom: 2px solid #0284c7;
    padding-bottom: 4px;
    margin: 20px 0 10px 0;
    page-break-after: avoid;
  }
  h3 {
    font-size: 11pt;
    color: #0f172a;
    margin: 13px 0 6px 0;
    page-break-after: avoid;
  }
  p, ul, ol { margin: 5px 0 8px 0; }
  li { margin-bottom: 3px; }

  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 8.8pt;
    page-break-inside: avoid;
  }
  th, td {
    border: 1px solid #cbd5e1;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
  }
  th {
    background: #f1f5f9;
    font-weight: 700;
    color: #0f172a;
  }

  .algo-box {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #0284c7;
    border-radius: 6px;
    padding: 10px 13px;
    margin: 10px 0 12px 0;
    page-break-inside: avoid;
  }
  .algo-title {
    font-weight: 700;
    font-size: 10.2pt;
    color: #0369a1;
    margin-bottom: 4px;
  }
  .formula {
    background: #0f172a;
    color: #e2e8f0;
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.8pt;
    padding: 7px 10px;
    border-radius: 6px;
    margin: 6px 0;
    white-space: pre-wrap;
  }
  .callout-warn {
    background: #fffbeb;
    border: 1px solid #fcd34d;
    border-left: 4px solid #d97706;
    border-radius: 6px;
    padding: 9px 12px;
    margin: 10px 0;
    font-size: 9.2pt;
    page-break-inside: avoid;
  }
  .arch-pre {
    background: #0f172a;
    color: #cbd5e1;
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.8pt;
    line-height: 1.38;
    padding: 10px 12px;
    border-radius: 8px;
    page-break-inside: avoid;
  }
  code {
    font-family: Consolas, "Courier New", monospace;
    background: #f1f5f9;
    padding: 1px 4px;
    border-radius: 3px;
    font-size: 8.8pt;
  }
  .page-break { page-break-before: always; }
</style>
</head>
<body>

<div class="cover">
  <div class="tag">IIT Madras Road Safety Project — Technical Documentation</div>
  <h1>SafeRoute AI</h1>
  <p>An AI-Based India-Wide Road Safety, Accident-Aware, and Weather-Aware Route Recommendation System</p>
</div>

<div class="kpi-grid">
  <div class="kpi">
    <div class="lbl">India Road Network</div>
    <div class="val">1,264,862 km</div>
    <div class="sub">1.10M nodes · 2.25M directed edges</div>
  </div>
  <div class="kpi">
    <div class="lbl">India Weather Grid</div>
    <div class="val">362 Points</div>
    <div class="sub">825,360 hourly rows (6.5°N–37.5°N)</div>
  </div>
  <div class="kpi">
    <div class="lbl">Validated Crashes</div>
    <div class="val">59,567 Rows</div>
    <div class="sub">45,962 snapped to 16,049 roads</div>
  </div>
  <div class="kpi">
    <div class="lbl">Routing Latency</div>
    <div class="val">1.0–1.4 sec</div>
    <div class="sub">Shortest, Safest &amp; Balanced across India</div>
  </div>
</div>

<h2>1. Project Overview &amp; Objectives</h2>
<p>
  <strong>SafeRoute AI</strong> recommends road travel corridors across all of India by jointly modeling
  <strong>static road geometry/infrastructure</strong>, <strong>historical crash frequency &amp; severity</strong>,
  and <strong>dynamic hourly meteorological hazards</strong>. For any origin and destination in India, the system
  computes and compares three distinct routes:
</p>
<ul>
  <li><strong>Shortest Route:</strong> Minimizes physical road distance (<code>length_m</code>).</li>
  <li><strong>Safest Route:</strong> Minimizes cumulative risk exposure using a non-linear composite safety penalty.</li>
  <li><strong>Balanced Route:</strong> Optimizes estimated travel time moderated by corridor risk exposure.</li>
</ul>

<h2>2. What Makes SafeRoute AI Different from Other Projects</h2>
<table>
  <thead>
    <tr>
      <th style="width:18%;">Dimension</th>
      <th style="width:37%;">Conventional Student / Map Projects</th>
      <th style="width:45%;">SafeRoute AI Implementation</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>Geographic Scope</th>
      <td>Restricted to one city or small bounding box (e.g., 10–30 km pilot).</td>
      <td>Full-India highway &amp; arterial backbone (<strong>1,264,861.85 km</strong> across <strong>1,106,688</strong> nodes and <strong>2,253,764</strong> directed edges), plus the <code>119,191</code>-edge Shillong street pilot.</td>
    </tr>
    <tr>
      <th>Graph Scalability</th>
      <td>In-memory Python NetworkX dicts that exhaust 16 GB RAM above ~200k nodes, or external Google/OSRM calls with no custom safety weights.</td>
      <td><strong>3-pass <code>pyosmium</code> topology contraction</strong> + <strong>SciPy CSR sparse matrix</strong> (<code>scipy.sparse.csgraph.dijkstra</code> in Cython), routing across India in <strong>1.0–1.4s</strong> inside ~550 MB RAM.</td>
    </tr>
    <tr>
      <th>Weather Coverage</th>
      <td>No weather awareness, or blind bounding-box downloads that miss North India and snap roads to ocean points.</td>
      <td><strong>362-point India-land grid</strong> (including Northern India &amp; Himalayas <code>24°–37.5°N</code>), <strong>3D spherical <code>cKDTree</code> <code>k=4</code> IDW</strong>, and <strong>7 hazard factors</strong> including visibility (fog) and snowfall/black ice.</td>
    </tr>
    <tr>
      <th>Temporal Adaptability</th>
      <td>Static weather snapshot frozen to one hour.</td>
      <td>Maps each edge to <code>matched_grid_id</code> so selecting any of <strong>2,280 hourly timestamps</strong> updates all 2.25M edges in milliseconds via NumPy vector indexing.</td>
    </tr>
    <tr>
      <th>Data Forensics</th>
      <td>Uses Kaggle accident CSVs uncritically with simple lat/lon rectangles.</td>
      <td>Point-in-polygon filtering against <code>india_adm0.geojson</code> (removing <code>431</code> ocean/foreign rows), detection of UK STATS19 <code>-1</code> sentinels &amp; inverted severity (<code>1 &gt; 2 &gt; 3</code>), and transparent synthetic-proxy disclosure.</td>
    </tr>
    <tr>
      <th>Cockpit Website</th>
      <td>Static HTML plots or basic form cards stacked over a small map iframe.</td>
      <td>Full-bleed <code>100dvh</code> frosted-glass Mobility Cockpit with keyless OpenStreetMap light/dark themes, glowing dual-stroke polylines, SVG Risk DNA bars, segment sparklines, and one-click hotspot fly-to.</td>
    </tr>
  </tbody>
</table>

<h2>3. End-to-End System Architecture</h2>
<pre class="arch-pre">
[India OSM PBF (1.72 GB)]       [Open-Meteo API (362 Grids)]      [AccidentsBig_final.csv (59,998)]
          |                                   |                                   |
   Phase 11: 3-Pass                    Phase 10: 7-Factor                  Phase 8 &amp; 9: ADM0 Polygon
   pyosmium Contraction                Risk + Hourly Profiles              Validation + 500m cKDTree Snap
          |                                   |                                   |
          +-------------------+---------------+-------------------+---------------+
                              |                                   |
                              v                                   v
            Phase 12: Composite Integration (india_routing_graph_integrated.npz)
            FinalRisk(e,t) = 0.45*Static(e) + 0.30*Accident(e) + 0.25*Weather(grid(e),t)
                              |
                              v
            Phase 13 &amp; 14: FastAPI Backend (CSR Dijkstra + WeatherService + AccidentService)
                              |  HTTP / JSON (Vite /api proxy)
                              v
            Phase 15 &amp; 16: React + Tailwind + Leaflet Cockpit (Adaptive Dark &amp; Light Mode)
</pre>

<div class="page-break"></div>

<h2>4. Complete Reference of Algorithms Used in SafeRoute AI</h2>

<div class="algo-box">
  <div class="algo-title">Algorithm 1: 3-Pass Memory-Lean Topology Contraction &amp; CSR Graph Builder (<code>build_india_road_network.py</code>)</div>
  <p>Loading all OSM shape vertices across India into Python objects exceeds 16 GB RAM. SafeRoute AI uses a streaming 3-pass algorithm over <code>india-261218.osm.pbf</code>:</p>
  <ol>
    <li><strong>Pass 1 — Topological Vertex Detection:</strong> Scans <code>906,969</code> drivable highway ways (<code>motorway</code>, <code>trunk</code>, <code>primary</code>, <code>secondary</code>, <code>tertiary</code> + links), packing <code>25,069,677</code> node references into a sorted <code>uint64</code> array. Any node that is a way endpoint or appears &ge; 2 times (intersection) is marked as a topological vertex (<code>1,106,689</code> vertices).</li>
    <li><strong>Pass 2 — Binary-Search Coordinate Streaming:</strong> Streams all OSM nodes sequentially and matches needed IDs via vectorized <code>np.searchsorted</code> into contiguous <code>float32</code> arrays (<code>25,069,677 / 25,069,677</code> matched in ~545 MB RAM).</li>
    <li><strong>Pass 3 — Degree-2 Contraction &amp; Haversine Integration:</strong> Splits ways only at topological vertices, contracting intermediate shape nodes into single edges while summing exact segment-by-segment geodesic Haversine distances (<code>R_E = 6,371,008.8 m</code>) and downsampling polylines to &le; 9 points.</li>
    <li><strong>CSR Compression &amp; Parallel-Edge Deduplication:</strong> Expands two-way and reverse-oneway (<code>-1</code>) tags into <code>2,253,764</code> directed edges, sorts by <code>(u, v, length_m)</code> via <code>np.lexsort</code>, keeps the shortest parallel edge, and builds Compressed Sparse Row (CSR) <code>indptr</code>/<code>indices</code> arrays.</li>
  </ol>
  <div class="formula">d_Haversine(p1, p2) = 2 * R_E * arcsin( sqrt( sin^2((lat2-lat1)/2) + cos(lat1)*cos(lat2)*sin^2((lon2-lon1)/2) ) )
Complexity: Pass 1-3 O(N_osm log N_needed) time | CSR Graph RAM ~150 MB for 2.25M directed edges</div>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 2: Static Road Infrastructure Risk Scoring (<code>build_india_road_network.py</code>)</div>
  <p>Each contracted edge is scored from 0 to 100 using a weighted multi-criteria engineering model with highway-class speed fallbacks:</p>
  <div class="formula">StaticRisk = clip( 0.35 * RoadTypeRisk + 0.25 * SurfaceRisk + 0.20 * LightingRisk + 0.20 * SpeedRisk + StructurePenalty, 0, 100 )

Weights &amp; Lookup Tiers:
- RoadTypeRisk : motorway=20, motorway_link=24, trunk=26, trunk_link=28, primary=32, secondary=38, tertiary=44, tertiary_link=46
- SurfaceRisk  : asphalt/paved/concrete=10, paving_stones=20, missing=25, compacted=28, gravel=34, unpaved=38, dirt=44, mud=55
- LightingRisk : lit=yes -&gt; 10 | missing/unknown -&gt; 25 | lit=no -&gt; 40
- SpeedRisk    : &lt;=30 km/h -&gt; 10 | &lt;=50 km/h -&gt; 20 | &lt;=70 km/h -&gt; 30 | &gt;70 km/h -&gt; 45
- StructurePenalty : +3.0 if bridge, +4.0 if tunnel
- Travel Time (ETA) : travel_min = (length_m / 1000) / max(speed_kmh, 5.0) * 60</div>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 3: Point-in-Polygon Boundary Filtering &amp; Sentinel Cleaning (<code>validate_accident_dataset.py</code>)</div>
  <p>Replaces naive lat/lon bounding-box checks with exact geometric containment against India's national polygon (<code>india_adm0.geojson</code>) using Shapely spatial predicates, removing <code>431</code> out-of-India / ocean coordinates. Converts UK STATS19 <code>-1</code> sentinel values to <code>NA</code> and corrects inverted severity polarity (Code <code>1</code> Fatal = weight <code>5.0</code>, Code <code>2</code> Serious = <code>2.5</code>, Code <code>3</code> Slight = <code>1.0</code>).</p>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 4: 3D Unit-Sphere (ECEF) cKDTree &amp; Exponential-Decay Accident Snapping (<code>integrate_accident_risk.py</code>)</div>
  <p>Standard Euclidean degree distances distort longitude by <code>cos(lat)</code> across India's <code>31°</code> latitude span. All spatial lookups convert geographic coordinates into 3D Earth-Centered Earth-Fixed (ECEF) unit-sphere vectors so chord distance maps strictly monotonically to great-circle distance:</p>
  <div class="formula">ECEF(lat, lon) = [ cos(lat)*cos(lon),  cos(lat)*sin(lon),  sin(lat) ]
d_km = 2 * R_E * arcsin( clip(||ECEF_a - ECEF_b||_2 / 2, 0, 1) )

Multi-Anchor Accident Snapping (3 anchors per edge: start u, midpoint, end v):
- Threshold: d_m &lt;= 500 m (snaps 45,962 / 59,567 = 77.16% of crashes onto 16,049 road segments)
- Distance Decay: w_d = exp(-d_m / 250.0)
- Length-Normalized Crash Intensity: I(e) = sum_{a in e}( severity_weight(a) * w_d(a) ) / sqrt( max(length_km(e), 0.05) )
- Log-Scaled Risk (0-100): AccidentRisk(e) = clip( 100 * ln(1 + I(e)) / ln(1 + P99(I_nonzero)), 0, 100 )</div>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 5: 7-Factor Vectorized Weather Hazard &amp; k=4 Spherical IDW Interpolation (<code>weather_risk_engine.py</code>)</div>
  <p>Evaluates 7 road-weather hazards across all <code>825,360</code> hourly grid observations using vectorized NumPy piecewise functions with a severe-hazard dominance floor (so extreme fog or thunderstorms are never diluted by averaging):</p>
  <div class="formula">1. PrecipRisk     = max( rain_intensity_tier(max(precip, rain + showers)), snowfall_tier(snowfall) ) [0..95]
2. VisibilityRisk = tier(vis_m: &lt;200:90, &lt;500:72, &lt;1000:52, &lt;2000:32, &lt;5000:12)
                    with floor 25.0 when relative_humidity &gt;= 95% and vis_m &lt; 5000m
3. WindRisk       = max( sustained_wind_tier(wind_speed_10m), gust_tier(wind_gusts_10m) ) [0..90]
4. TempRisk       = 65 if T&lt;=0C | 35 if T&lt;=3C | 45 if T&gt;=45C | 22 if T&gt;=41C | 0 otherwise
5. CodeRisk       = WMO weather code lookup (0..92; fog 45/48: 35-48, heavy rain 65: 58, storm 95-99: 70-92)

WeatherRisk = clip( max( 0.28*Precip + 0.24*Vis + 0.22*Code + 0.16*Wind + 0.10*Temp,
                         0.72 * max_component ), 0, 100 )

Spatial Interpolation onto Road Midpoints (3D-sphere cKDTree, k=4 nearest India-land grids):
w_i = 1 / max(d_km_i, 0.5)^2 ;   Val_road = sum_{i=1..4}( w_i * Val_grid_i ) / sum_{i=1..4}( w_i )</div>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 6: Dynamic Multi-Source Composite Risk Fusion (<code>build_final_risk_dataset.py</code> &amp; <code>routing_service.py</code>)</div>
  <p>Each graph edge stores its integer <code>matched_grid_id</code> (<code>1..362</code>). When a user selects any departure hour <code>t</code>, dynamic weather risk is broadcast across all <code>2,253,764</code> directed edges in <strong>O(E)</strong> (~2 ms) via single-array indexing:</p>
  <div class="formula">edge_weather(t) = grid_weather_vector(t)[matched_grid_id]
FinalRisk(e, t) = clip( 0.45 * StaticRisk(e) + 0.30 * AccidentRisk(e) + 0.25 * edge_weather(e, t), 0, 100 )</div>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 7: Connected-Component Snapping &amp; Multi-Objective Dijkstra Optimization (<code>routing_service.py</code>)</div>
  <ol>
    <li><strong>Mainland Connected Component Filtering:</strong> At startup, <code>scipy.sparse.csgraph.connected_components(directed=False)</code> identifies the largest connected road component across India, restricting origin/destination <code>cKDTree</code> snapping so every mainland pair is guaranteed reachable.</li>
    <li><strong>Multi-Objective Edge Cost Functions (all strictly positive for Dijkstra optimality):</strong>
      <div class="formula">Shortest(e) = length_m(e)
Safest(e)   = length_m(e) * ( 1.0 + 4.5 * (FinalRisk(e, t) / 100.0)^1.5 )
Balanced(e) = travel_min(e) * ( 1.0 + 1.6 * (FinalRisk(e, t) / 100.0) )</div>
    </li>
    <li><strong>Shortest-Path Solver &amp; Path Reconstruction:</strong> Executes Cython-compiled <code>scipy.sparse.csgraph.dijkstra</code> (<code>O((V + E) log V)</code>), backtracks <code>predecessors</code>, resolves CSR edge indices via <code>np.searchsorted</code> (<code>O(log deg)</code>), reverses polylines where <code>is_reversed == 1</code>, and fetches road metadata via PyArrow row-group filtering.</li>
  </ol>
</div>

<div class="algo-box">
  <div class="algo-title">Algorithm 8: Frontend Keyless Tile Filtering, Polyline Decimation &amp; Tri-State Theme Engine (<code>frontend/src/</code>)</div>
  <p>To keep browser rendering smooth across multi-thousand-kilometer corridors and support offline-keyless dark mode:</p>
  <ul>
    <li><strong>Polyline Vertex Cap:</strong> Routes exceeding <code>2,500</code> points are uniformly decimated while preserving start/end anchors for 60 fps Leaflet rendering.</li>
    <li><strong>CSS Dark-Cockpit Tile Filter:</strong> Applies <code>invert(100%) hue-rotate(180deg) brightness(92%) contrast(92%) saturate(82%)</code> strictly to <code>.leaflet-tile-pane</code> when Night Cockpit mode is active, leaving glowing route polylines and markers untouched.</li>
    <li><strong>FOUC-Free Theme Machine:</strong> Synchronizes <code>localStorage</code>, inline <code>&lt;meta name="color-scheme"&gt;</code>, CSS <code>:has()</code> selectors, and <code>light-dark()</code> tokens across System, Light, and Dark states.</li>
  </ul>
</div>

<div class="page-break"></div>

<h2>5. Dataset Summary &amp; Forensic Transparency</h2>
<table>
  <thead>
    <tr>
      <th>Dataset</th>
      <th>Source / Pipeline</th>
      <th>Scale &amp; Coverage</th>
      <th>Authenticity &amp; Modeling Notes</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>Road Network</th>
      <td><code>india-261218.osm.pbf</code> (OpenStreetMap India)</td>
      <td><code>1,106,688</code> nodes, <code>1,385,036</code> segments, <code>1,264,861.85 km</code></td>
      <td>100% real OSM geometry &amp; highway tags; missing <code>maxspeed</code>/<code>surface</code>/<code>lit</code> use deterministic defaults.</td>
    </tr>
    <tr>
      <th>India Weather</th>
      <td>Open-Meteo API (<code>download_india_weather_v2.py</code>)</td>
      <td><code>362</code> India-land grids, <code>825,360</code> hourly rows (<code>2026-09-18</code> to <code>2026-12-21</code>)</td>
      <td>100% real meteorological data across all 5 latitude bands (<code>6.5°N–37.5°N</code>); 95-day recent+forecast window due to archive daily quota cap.</td>
    </tr>
    <tr>
      <th>Accident History</th>
      <td><code>AccidentsBig_final.csv</code> &rarr; <code>AccidentsBig_validated.csv</code></td>
      <td><code>59,567</code> India-land rows (<code>431</code> non-India removed); <code>45,962</code> snapped</td>
      <td>Real rows from provided file, but Phase 8 forensics proved UK STATS19 (2018) attributes paired with synthetic Indian city coordinates (<code>0</code> in Shillong).</td>
    </tr>
  </tbody>
</table>

<div class="callout-warn">
  <strong>Scientific Integrity Note:</strong> <code>FinalRisk</code> is a transparent <strong>composite safety index (0–100)</strong> for relative route comparison, not a calibrated statistical crash probability. For deployment with government data, <code>AccidentsBig_validated.csv</code> can be replaced directly with authentic MoRTH / iRAD GPS crash records without changing any downstream code.
</div>

<h2>6. Backend API &amp; Frontend Cockpit Inventory</h2>

<h3>6.1 FastAPI Endpoints (<code>backend/main.py</code>)</h3>
<table>
  <thead>
    <tr>
      <th>Method &amp; Path</th>
      <th>Module</th>
      <th>Purpose</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><code>GET /health</code></td><td><code>backend/main.py</code></td><td>Service liveness probe.</td></tr>
    <tr><td><code>GET /api/dashboard/overview</code></td><td><code>routes/dashboard.py</code></td><td>Nationwide graph, 362-grid weather, and accident summary telemetry.</td></tr>
    <tr><td><code>GET /api/routes/cities?q=</code></td><td><code>routes/routing.py</code></td><td>Searchable catalog of 76 Indian cities across all states &amp; UTs.</td></tr>
    <tr><td><code>POST /api/routes/calculate</code></td><td><code>routes/routing.py</code></td><td>Computes Shortest, Safest, and Balanced routes with Risk DNA &amp; polylines.</td></tr>
    <tr><td><code>GET /api/weather/timestamps, /grid, /regions, /point</code></td><td><code>routes/weather.py</code></td><td>Hourly timestamp list, 362-grid map snapshot, 13-region stats, and nearest-grid point query.</td></tr>
    <tr><td><code>GET /api/accidents/summary, /hotspots, /clusters, /nearby</code></td><td><code>routes/accidents.py</code></td><td>Severity counts, top 200 road hotspots, 0.25° clusters, and radius search.</td></tr>
  </tbody>
</table>

<h3>6.2 React + Tailwind + Leaflet Cockpit (<code>frontend/src/</code>)</h3>
<ul>
  <li><strong>Full-Bleed Map &amp; Keyless Dark/Light Basemaps (<code>IndiaMap.jsx</code>, <code>index.css</code>):</strong> Uses keyless OpenStreetMap tiles (<code>tile.openstreetmap.org</code>) with a CSS tile-pane inversion filter in Night Cockpit mode, preserving full-color glowing dual-stroke route polylines, Origin/Destination halos, 362-point weather radar dots, and accident clusters.</li>
  <li><strong>Tri-State Theme Engine (<code>useColorScheme.js</code>, <code>index.html</code>):</strong> Supports System Default, Daylight Mode, and Night Cockpit via <code>&lt;meta name="color-scheme"&gt;</code>, inline FOUC prevention, <code>localStorage</code> persistence, and CSS <code>light-dark()</code> tokens.</li>
  <li><strong>Interactive Navigation &amp; Visual Analytics:</strong> Autocomplete <code>CityCombobox.jsx</code> with Swap &amp; Map Pick, 5 one-click Indian corridor presets, SVG Risk DNA comparison bars &amp; route segment sparkline (<code>RouteComparison.jsx</code>), 13-region weather hazard matrix (<code>WeatherDashboard.jsx</code>), and one-click <strong>Locate</strong> hotspot fly-to (<code>AccidentInsights.jsx</code>).</li>
</ul>

<h2>7. End-to-End Verification Results (Phase 17)</h2>
<p>Verified via <code>scripts/test_backend_e2e.py</code> (FastAPI <code>TestClient</code>) and <code>vite build</code> (<code>1,589</code> modules built in <code>4.48s</code>):</p>
<table>
  <thead>
    <tr>
      <th>India Corridor</th>
      <th>API Time</th>
      <th>Shortest Route</th>
      <th>Safest Route</th>
      <th>Balanced Route</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>New Delhi &rarr; Jaipur</td><td>1.19s</td><td>258.52 km (risk 13.52)</td><td>258.63 km (risk 13.23)</td><td>295.87 km (185.9 min)</td></tr>
    <tr><td>Mumbai &rarr; Pune</td><td>1.21s</td><td>139.86 km (risk 14.56)</td><td>140.98 km (risk 13.59)</td><td>140.85 km (105.2 min)</td></tr>
    <tr><td>Guwahati &rarr; Shillong</td><td>1.43s</td><td>96.88 km (risk 12.07)</td><td>96.88 km (risk 12.07)</td><td>102.10 km (91.1 min)</td></tr>
    <tr><td>Bengaluru &rarr; Chennai</td><td>1.32s</td><td>322.68 km (risk 12.42)</td><td>322.97 km (risk 12.08)</td><td>348.00 km (263.1 min)</td></tr>
    <tr><td>Chandigarh &rarr; Shimla</td><td>1.01s</td><td>108.82 km (risk 11.95)</td><td>108.87 km (risk 11.92)</td><td>112.84 km (106.1 min)</td></tr>
  </tbody>
</table>

<h2>8. Why No Supervised Train / Test ML Was Used (Design Justification)</h2>
<p>SafeRoute AI deliberately uses <strong>deterministic multi-criteria risk modeling + Dijkstra graph optimization</strong> rather than a supervised machine learning <code>train / test</code> split:</p>
<ul>
  <li><strong>Optimization vs. Classification:</strong> Computing Shortest, Safest, and Balanced paths across <code>2.25M</code> edges is an exact Operations Research shortest-path problem solved deterministically by Dijkstra&rsquo;s algorithm, which requires no training loop.</li>
  <li><strong>Temporal Mismatch:</strong> <code>AccidentsBig_validated.csv</code> covers <code>2018</code>, whereas the live Open-Meteo dataset covers Sept&ndash;Dec <code>2026</code>; joining non-overlapping years to train a weather-crash model would be invalid.</li>
  <li><strong>Synthetic Crash Coordinates &amp; Missing Exposure:</strong> Phase 8 forensics showed <code>AccidentsBig</code> combines UK STATS19 attributes with synthetic Indian city-box coordinates (<code>0</code> in Shillong/South 24 Parganas), and OSM lacks traffic volume (<code>AADT</code>) and ~97% of <code>maxspeed</code>/<code>surface</code>/<code>lit</code> tags. Training ML on these files would memorize synthetic clusters rather than real road risk.</li>
  <li><strong>Explainable Composite Index &amp; Future Phase 18 ML Path:</strong> The <code>0&ndash;100</code> composite index is transparent and interpretable. When authentic Indian <strong>MoRTH / iRAD</strong> GPS crash logs, matching historical weather, and traffic exposure become available, a spatial-temporal <code>train / test</code> split (Poisson / XGBoost) can directly replace the heuristic weights.</li>
</ul>

<h2>9. How to Run Locally</h2>
<div class="formula">1. Quick launch : .\start_saferoute.ps1
2. Backend API  : d:\SafeRouteAi\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000
3. Frontend UI  : cd d:\SafeRouteAi\frontend ; npm.cmd run dev
4. URLs         : App http://127.0.0.1:5173   |   API Docs http://127.0.0.1:8000/docs</div>

</body>
</html>
"""


def main() -> None:
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(HTML_CONTENT, encoding="utf-8")

    browser = EDGE_EXE if EDGE_EXE.exists() else CHROME_EXE
    if not browser.exists():
        raise FileNotFoundError("Neither Microsoft Edge nor Google Chrome was found for headless PDF printing.")

    target_pdf = PDF_OUT
    if target_pdf.exists():
        try:
            target_pdf.unlink()
        except PermissionError:
            target_pdf = BASE_DIR / "SafeRoute_AI_Documentation_v2.pdf"
            if target_pdf.exists():
                target_pdf.unlink()

    profile_dir = BASE_DIR / "temp" / "pdf_browser_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--user-data-dir={profile_dir}",
        f"--print-to-pdf={target_pdf}",
        HTML_OUT.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True)
    if not target_pdf.exists():
        raise RuntimeError(f"PDF was not generated at {target_pdf}")
    print(f"PDF generated successfully: {target_pdf} ({target_pdf.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
