"""Phase 11: India-wide road network extraction, static road risk, and graph builder.

Streams dataset/OpenStreetMap/india-261218.osm.pbf using pyosmium in 3 memory-lean
passes (< 1 GB peak RAM) to extract India's nationwide drivable highway & arterial
network (motorway, trunk, primary, secondary, tertiary + links), contracts
degree-2 shape vertices into topological intersection edges with exact polyline
lengths and simplified display geometry, computes static road risk scores, and
saves Parquet datasets + a fast CSR directed routing graph.
"""

from __future__ import annotations

import json
import math
import time
from array import array
from pathlib import Path

import numpy as np
import osmium
import pandas as pd
from scipy import sparse


BASE_DIR = Path(__file__).resolve().parent.parent
PBF_FILE = BASE_DIR / "dataset" / "OpenStreetMap" / "india-261218.osm.pbf"
OUT_DIR = BASE_DIR / "dataset" / "road_network"

NODES_PARQUET = OUT_DIR / "india_road_nodes.parquet"
EDGES_PARQUET = OUT_DIR / "india_road_edges.parquet"
RISK_PARQUET = OUT_DIR / "india_road_risk.parquet"
GRAPH_NPZ = OUT_DIR / "india_routing_graph.npz"
REPORT_TXT = OUT_DIR / "india_road_network_report.txt"

HIGHWAY_TYPES = {
    "motorway", "motorway_link",
    "trunk", "trunk_link",
    "primary", "primary_link",
    "secondary", "secondary_link",
    "tertiary", "tertiary_link",
}

ROAD_TYPE_RISK = {
    "motorway": 20.0,
    "motorway_link": 24.0,
    "trunk": 26.0,
    "trunk_link": 28.0,
    "primary": 32.0,
    "primary_link": 34.0,
    "secondary": 38.0,
    "secondary_link": 40.0,
    "tertiary": 44.0,
    "tertiary_link": 46.0,
}

DEFAULT_SPEED_KMH = {
    "motorway": 90.0,
    "motorway_link": 50.0,
    "trunk": 70.0,
    "trunk_link": 45.0,
    "primary": 55.0,
    "primary_link": 40.0,
    "secondary": 45.0,
    "secondary_link": 35.0,
    "tertiary": 35.0,
    "tertiary_link": 30.0,
}

SURFACE_RISK = {
    "asphalt": 10.0,
    "paved": 10.0,
    "concrete": 10.0,
    "concrete:plates": 14.0,
    "paving_stones": 20.0,
    "cobblestone": 25.0,
    "compacted": 28.0,
    "gravel": 34.0,
    "fine_gravel": 30.0,
    "unpaved": 38.0,
    "dirt": 44.0,
    "earth": 44.0,
    "ground": 44.0,
    "sand": 48.0,
    "mud": 55.0,
}


def haversine_vec_m(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Vectorized Haversine distance in meters between consecutive coordinate pairs."""
    r = 6371008.8
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def parse_speed_kmh(raw_speed: str | None, highway: str) -> float:
    """Parse OSM maxspeed string to numeric km/h with highway-based fallback."""
    if not raw_speed:
        return DEFAULT_SPEED_KMH.get(highway, 40.0)
    s = raw_speed.strip().lower()
    if "mph" in s:
        digits = "".join(ch for ch in s.split("mph")[0] if ch.isdigit() or ch == ".")
        if digits:
            return round(float(digits) * 1.60934, 1)
    if "urban" in s:
        return 40.0
    if "rural" in s:
        return 60.0
    digits = ""
    for ch in s:
        if ch.isdigit() or ch == ".":
            digits += ch
        elif digits:
            break
    if digits:
        try:
            val = float(digits)
            if 5.0 <= val <= 160.0:
                return val
        except ValueError:
            pass
    return DEFAULT_SPEED_KMH.get(highway, 40.0)


def compute_static_risk(highway: str, surface: str | None, lit: str | None, speed_kmh: float, bridge: str | None, tunnel: str | None) -> tuple[float, float, float, float, float]:
    """Compute component static road risks and combined score (0-100)."""
    rt_risk = ROAD_TYPE_RISK.get(highway, 45.0)
    surf_risk = SURFACE_RISK.get(surface.lower().strip(), 25.0) if surface else 25.0

    if lit is None:
        lit_risk = 25.0
    elif lit.lower().strip() == "yes":
        lit_risk = 10.0
    elif lit.lower().strip() == "no":
        lit_risk = 40.0
    else:
        lit_risk = 25.0

    if speed_kmh <= 30:
        spd_risk = 10.0
    elif speed_kmh <= 50:
        spd_risk = 20.0
    elif speed_kmh <= 70:
        spd_risk = 30.0
    else:
        spd_risk = 45.0

    score = 0.35 * rt_risk + 0.25 * surf_risk + 0.20 * lit_risk + 0.20 * spd_risk
    if bridge and bridge.lower() not in {"no", "false", "0"}:
        score += 3.0
    if tunnel and tunnel.lower() not in {"no", "false", "0"}:
        score += 4.0

    score = float(min(100.0, max(0.0, round(score, 2))))
    return rt_risk, surf_risk, lit_risk, spd_risk, score


class WayRefCollector(osmium.SimpleHandler):
    """Pass 1: Collect all node references and endpoints from selected highway ways."""

    def __init__(self) -> None:
        super().__init__()
        self.all_refs = array("Q")
        self.endpoints = array("Q")
        self.way_count = 0

    def way(self, w) -> None:
        hw = w.tags.get("highway")
        if hw not in HIGHWAY_TYPES or len(w.nodes) < 2:
            return
        self.way_count += 1
        self.endpoints.append(w.nodes[0].ref)
        self.endpoints.append(w.nodes[-1].ref)
        for n in w.nodes:
            self.all_refs.append(n.ref)


class NodeCoordCollector(osmium.SimpleHandler):
    """Pass 2: Stream nodes and store coordinates only for needed_nodes."""

    def __init__(self, needed_nodes: np.ndarray) -> None:
        super().__init__()
        self.needed_nodes = needed_nodes
        self.n_needed = len(needed_nodes)
        self.lats = np.full(self.n_needed, np.nan, dtype=np.float32)
        self.lons = np.full(self.n_needed, np.nan, dtype=np.float32)
        self.buf_ids = []
        self.buf_lats = []
        self.buf_lons = []

    def _flush(self) -> None:
        if not self.buf_ids:
            return
        ids_arr = np.asarray(self.buf_ids, dtype=np.uint64)
        idx = np.searchsorted(self.needed_nodes, ids_arr)
        valid = (idx < self.n_needed) & (self.needed_nodes[np.minimum(idx, self.n_needed - 1)] == ids_arr)
        if np.any(valid):
            matched_idx = idx[valid]
            self.lats[matched_idx] = np.asarray(self.buf_lats, dtype=np.float32)[valid]
            self.lons[matched_idx] = np.asarray(self.buf_lons, dtype=np.float32)[valid]
        self.buf_ids.clear()
        self.buf_lats.clear()
        self.buf_lons.clear()

    def node(self, n) -> None:
        if not n.location.valid():
            return
        self.buf_ids.append(n.id)
        self.buf_lats.append(n.location.lat)
        self.buf_lons.append(n.location.lon)
        if len(self.buf_ids) >= 250_000:
            self._flush()

    def finalize(self) -> None:
        self._flush()


class EdgeBuilder(osmium.SimpleHandler):
    """Pass 3: Contract degree-2 vertices and build topological highway segments."""

    def __init__(
        self,
        needed_nodes: np.ndarray,
        lats: np.ndarray,
        lons: np.ndarray,
        topo_nodes: np.ndarray,
    ) -> None:
        super().__init__()
        self.needed_nodes = needed_nodes
        self.lats = lats
        self.lons = lons
        self.topo_nodes = topo_nodes
        self.n_topo = len(topo_nodes)
        self.cols: dict[str, list] = {
            "edge_id": [], "osm_way_id": [], "u": [], "v": [],
            "highway": [], "name": [], "ref": [], "oneway": [],
            "maxspeed_kmh": [], "lanes": [], "surface": [], "lit": [],
            "bridge": [], "tunnel": [], "length_m": [],
            "u_lat": [], "u_lon": [], "v_lat": [], "v_lon": [],
            "mid_lat": [], "mid_lon": [], "polyline_json": [],
            "road_type_risk": [], "surface_risk": [], "lighting_risk": [],
            "speed_risk": [], "static_risk_score": [],
        }
        self.edge_id = 1

    def way(self, w) -> None:
        hw = w.tags.get("highway")
        if hw not in HIGHWAY_TYPES or len(w.nodes) < 2:
            return

        raw_ids = np.array([n.ref for n in w.nodes], dtype=np.uint64)
        n_idx = np.searchsorted(self.needed_nodes, raw_ids)
        seg_lats = self.lats[n_idx]
        seg_lons = self.lons[n_idx]
        if np.any(np.isnan(seg_lats)) or np.any(np.isnan(seg_lons)):
            return

        t_idx = np.searchsorted(self.topo_nodes, raw_ids)
        is_topo = (t_idx < self.n_topo) & (
            self.topo_nodes[np.minimum(t_idx, self.n_topo - 1)] == raw_ids
        )
        is_topo[0] = True
        is_topo[-1] = True
        split_positions = np.flatnonzero(is_topo)

        # Parse way attributes once per way
        oneway_tag = (w.tags.get("oneway") or "").strip().lower()
        junction_tag = (w.tags.get("junction") or "").strip().lower()
        if oneway_tag in {"yes", "true", "1"}:
            oneway = "yes"
        elif oneway_tag in {"-1", "reverse"}:
            oneway = "-1"
        elif oneway_tag == "no":
            oneway = "no"
        elif hw == "motorway" or junction_tag == "roundabout":
            oneway = "yes"
        else:
            oneway = "no"

        name = w.tags.get("name")
        ref = w.tags.get("ref")
        surface = w.tags.get("surface")
        lit = w.tags.get("lit")
        bridge = w.tags.get("bridge")
        tunnel = w.tags.get("tunnel")
        lanes = w.tags.get("lanes")
        raw_speed = w.tags.get("maxspeed")
        speed_kmh = parse_speed_kmh(raw_speed, hw)
        rt_r, sf_r, lt_r, sp_r, static_risk = compute_static_risk(
            hw, surface, lit, speed_kmh, bridge, tunnel
        )

        step_dists = haversine_vec_m(seg_lats[:-1], seg_lons[:-1], seg_lats[1:], seg_lons[1:])

        for i in range(len(split_positions) - 1):
            a = int(split_positions[i])
            b = int(split_positions[i + 1])
            if b <= a:
                continue
            u_id = int(raw_ids[a])
            v_id = int(raw_ids[b])
            if u_id == v_id and b - a <= 2:
                continue

            length_m = float(step_dists[a:b].sum())
            if length_m <= 0.1:
                continue

            sub_lats = seg_lats[a : b + 1]
            sub_lons = seg_lons[a : b + 1]

            # Compact polyline up to ~9 vertices for smooth map rendering
            if len(sub_lats) > 9:
                sample_idx = np.unique(np.round(np.linspace(0, len(sub_lats) - 1, 9)).astype(int))
                poly = [
                    [round(float(sub_lats[k]), 5), round(float(sub_lons[k]), 5)]
                    for k in sample_idx
                ]
            else:
                poly = [
                    [round(float(sub_lats[k]), 5), round(float(sub_lons[k]), 5)]
                    for k in range(len(sub_lats))
                ]

            mid_k = len(sub_lats) // 2
            c = self.cols
            c["edge_id"].append(self.edge_id)
            c["osm_way_id"].append(int(w.id))
            c["u"].append(u_id)
            c["v"].append(v_id)
            c["highway"].append(hw)
            c["name"].append(name)
            c["ref"].append(ref)
            c["oneway"].append(oneway)
            c["maxspeed_kmh"].append(speed_kmh)
            c["lanes"].append(lanes)
            c["surface"].append(surface)
            c["lit"].append(lit)
            c["bridge"].append(bridge)
            c["tunnel"].append(tunnel)
            c["length_m"].append(round(length_m, 2))
            c["u_lat"].append(round(float(sub_lats[0]), 6))
            c["u_lon"].append(round(float(sub_lons[0]), 6))
            c["v_lat"].append(round(float(sub_lats[-1]), 6))
            c["v_lon"].append(round(float(sub_lons[-1]), 6))
            c["mid_lat"].append(round(float(sub_lats[mid_k]), 6))
            c["mid_lon"].append(round(float(sub_lons[mid_k]), 6))
            c["polyline_json"].append(json.dumps(poly, separators=(",", ":")))
            c["road_type_risk"].append(rt_r)
            c["surface_risk"].append(sf_r)
            c["lighting_risk"].append(lt_r)
            c["speed_risk"].append(sp_r)
            c["static_risk_score"].append(static_risk)
            self.edge_id += 1


def build_csr_graph(nodes_df: pd.DataFrame, edges_df: pd.DataFrame) -> None:
    """Build directed CSR sparse routing index storing forward/reverse edge arrays."""
    node_ids = nodes_df["node_id"].to_numpy(dtype=np.int64)
    # Sort node_ids so searchsorted maps OSM node ID -> compact 0..N-1 graph index
    sort_order = np.argsort(node_ids)
    sorted_node_ids = node_ids[sort_order]
    sorted_lats = nodes_df["lat"].to_numpy(dtype=np.float32)[sort_order]
    sorted_lons = nodes_df["lon"].to_numpy(dtype=np.float32)[sort_order]

    u_idx = np.searchsorted(sorted_node_ids, edges_df["u"].to_numpy(dtype=np.int64))
    v_idx = np.searchsorted(sorted_node_ids, edges_df["v"].to_numpy(dtype=np.int64))
    length_m = edges_df["length_m"].to_numpy(dtype=np.float32)
    speed_kmh = edges_df["maxspeed_kmh"].to_numpy(dtype=np.float32)
    travel_min = (length_m / 1000.0) / np.maximum(speed_kmh, 5.0) * 60.0
    static_risk = edges_df["static_risk_score"].to_numpy(dtype=np.float32)
    edge_id_arr = edges_df["edge_id"].to_numpy(dtype=np.int32)

    oneway = edges_df["oneway"].astype(str).to_numpy()
    fwd_mask = oneway != "-1"
    rev_mask = oneway != "yes"

    dir_u = np.concatenate([u_idx[fwd_mask], v_idx[rev_mask]]).astype(np.int32)
    dir_v = np.concatenate([v_idx[fwd_mask], u_idx[rev_mask]]).astype(np.int32)
    dir_edge_id = np.concatenate([edge_id_arr[fwd_mask], edge_id_arr[rev_mask]]).astype(np.int32)
    dir_len_m = np.concatenate([length_m[fwd_mask], length_m[rev_mask]]).astype(np.float32)
    dir_time_min = np.concatenate([travel_min[fwd_mask], travel_min[rev_mask]]).astype(np.float32)
    dir_risk = np.concatenate([static_risk[fwd_mask], static_risk[rev_mask]]).astype(np.float32)
    dir_is_rev = np.concatenate([
        np.zeros(fwd_mask.sum(), dtype=np.uint8),
        np.ones(rev_mask.sum(), dtype=np.uint8),
    ])

    # Sort directed edges by (dir_u, dir_v) and keep shortest parallel edge for clean CSR
    order = np.lexsort((dir_len_m, dir_v, dir_u))
    dir_u = dir_u[order]
    dir_v = dir_v[order]
    dir_edge_id = dir_edge_id[order]
    dir_len_m = dir_len_m[order]
    dir_time_min = dir_time_min[order]
    dir_risk = dir_risk[order]
    dir_is_rev = dir_is_rev[order]

    # Deduplicate parallel (u, v) edges keeping the shortest length
    if len(dir_u) > 1:
        keep = np.ones(len(dir_u), dtype=bool)
        keep[1:] = (dir_u[1:] != dir_u[:-1]) | (dir_v[1:] != dir_v[:-1])
        dir_u = dir_u[keep]
        dir_v = dir_v[keep]
        dir_edge_id = dir_edge_id[keep]
        dir_len_m = dir_len_m[keep]
        dir_time_min = dir_time_min[keep]
        dir_risk = dir_risk[keep]
        dir_is_rev = dir_is_rev[keep]

    n_nodes = len(sorted_node_ids)
    # Build CSR row pointers directly from sorted dir_u
    counts = np.bincount(dir_u, minlength=n_nodes)
    indptr = np.zeros(n_nodes + 1, dtype=np.int32)
    np.cumsum(counts, out=indptr[1:])

    np.savez_compressed(
        GRAPH_NPZ,
        node_osm_id=sorted_node_ids,
        node_lat=sorted_lats,
        node_lon=sorted_lons,
        indptr=indptr,
        indices=dir_v,
        edge_id=dir_edge_id,
        length_m=dir_len_m,
        travel_min=dir_time_min,
        static_risk=dir_risk,
        is_reversed=dir_is_rev,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not PBF_FILE.exists():
        raise FileNotFoundError(f"India PBF file missing: {PBF_FILE}")

    t_start = time.time()
    print("=" * 70)
    print("SAFEROUTE AI - PHASE 11: INDIA-WIDE ROAD NETWORK EXTRACTION")
    print("=" * 70)

    # Pass 1
    print("[Pass 1/3] Collecting highway node references...")
    t0 = time.time()
    collector = WayRefCollector()
    collector.apply_file(str(PBF_FILE), locations=False)
    all_refs = np.frombuffer(collector.all_refs, dtype=np.uint64).copy()
    endpoints = np.frombuffer(collector.endpoints, dtype=np.uint64).copy()
    del collector.all_refs, collector.endpoints
    all_refs.sort()
    needed_nodes = np.unique(all_refs)

    # Topological vertices: endpoints OR nodes shared by >= 2 way occurrences
    dup_mask = np.zeros(len(all_refs), dtype=bool)
    dup_mask[1:] = all_refs[1:] == all_refs[:-1]
    shared_nodes = np.unique(all_refs[dup_mask])
    topo_nodes = np.unique(np.concatenate([endpoints, shared_nodes]))
    del all_refs, endpoints, dup_mask, shared_nodes
    print(f"  Ways: {collector.way_count:,} | Needed nodes: {len(needed_nodes):,} | Topo vertices: {len(topo_nodes):,} ({time.time()-t0:.1f}s)")

    # Pass 2
    print("[Pass 2/3] Streaming node coordinates from PBF...")
    t0 = time.time()
    coord_collector = NodeCoordCollector(needed_nodes)
    coord_collector.apply_file(str(PBF_FILE), locations=False)
    coord_collector.finalize()
    lats = coord_collector.lats
    lons = coord_collector.lons
    del coord_collector
    print(f"  Matched coordinates: {int(np.sum(~np.isnan(lats))):,} / {len(needed_nodes):,} ({time.time()-t0:.1f}s)")

    # Pass 3
    print("[Pass 3/3] Building contracted India highway edges & static risk...")
    t0 = time.time()
    builder = EdgeBuilder(needed_nodes, lats, lons, topo_nodes)
    builder.apply_file(str(PBF_FILE), locations=False)
    edges_df = pd.DataFrame(builder.cols)
    del builder, needed_nodes, lats, lons, topo_nodes
    print(f"  Contracted edges built: {len(edges_df):,} ({time.time()-t0:.1f}s)")

    # Build deduplicated topological nodes table
    u_nodes = edges_df[["u", "u_lat", "u_lon"]].rename(columns={"u": "node_id", "u_lat": "lat", "u_lon": "lon"})
    v_nodes = edges_df[["v", "v_lat", "v_lon"]].rename(columns={"v": "node_id", "v_lat": "lat", "v_lon": "lon"})
    nodes_df = pd.concat([u_nodes, v_nodes], ignore_index=True).drop_duplicates(subset=["node_id"]).reset_index(drop=True)

    # Save nodes, edges, static risk
    nodes_df.to_parquet(NODES_PARQUET, index=False)
    edges_df.to_parquet(EDGES_PARQUET, index=False)

    risk_cols = [
        "edge_id", "osm_way_id", "u", "v", "highway", "length_m",
        "maxspeed_kmh", "surface", "lit", "oneway",
        "mid_lat", "mid_lon", "road_type_risk", "surface_risk",
        "lighting_risk", "speed_risk", "static_risk_score",
    ]
    edges_df[risk_cols].to_parquet(RISK_PARQUET, index=False)

    print("[Graph] Building directed CSR routing graph...")
    build_csr_graph(nodes_df, edges_df)

    total_km = float(edges_df["length_m"].sum() / 1000.0)
    hw_counts = edges_df["highway"].value_counts()
    report = [
        "=" * 70,
        "SAFEROUTE AI - PHASE 11: INDIA-WIDE ROAD NETWORK REPORT",
        "=" * 70,
        f"Source PBF               : {PBF_FILE}",
        f"Topological Road Nodes   : {len(nodes_df):,}",
        f"Contracted Road Edges    : {len(edges_df):,}",
        f"Total Extracted Road Km  : {total_km:,.2f} km",
        f"Mean Static Road Risk    : {edges_df['static_risk_score'].mean():.2f}",
        f"Elapsed Time             : {time.time() - t_start:.1f} s",
        "",
        "Highway Class Distribution (Contracted Segments):",
        hw_counts.to_string(),
        "",
        "Generated Artifacts:",
        f"  Nodes Parquet : {NODES_PARQUET}",
        f"  Edges Parquet : {EDGES_PARQUET}",
        f"  Risk Parquet  : {RISK_PARQUET}",
        f"  CSR Graph NPZ : {GRAPH_NPZ}",
        "=" * 70,
    ]
    REPORT_TXT.write_text("\n".join(report), encoding="utf-8")

    print("\n" + "\n".join(report))


if __name__ == "__main__":
    main()
