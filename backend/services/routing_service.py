"""Phase 13: India-wide Shortest / Safest / Balanced routing engine."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from backend.schemas.route_schemas import (
    CoordinateInput,
    RiskBreakdown,
    RouteOption,
    RouteRequest,
    RouteResponse,
    RouteSegmentSummary,
)
from backend.services.weather_service import WeatherService
from scripts.weather_risk_engine import chord_to_km, latlon_to_ecef_unit


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ROAD_DIR = BASE_DIR / "dataset" / "road_network"
GRAPH_NPZ = ROAD_DIR / "india_routing_graph_integrated.npz"
EDGES_PARQUET = ROAD_DIR / "india_road_edges.parquet"
ACC_PARQUET = ROAD_DIR / "india_road_accident_risk.parquet"

W_STATIC = 0.45
W_ACCIDENT = 0.30
W_WEATHER = 0.25


class IndiaRoutingService:
    """Fast CSR-backed India-wide routing service with dynamic weather & accident risk."""

    def __init__(self, weather_service: WeatherService) -> None:
        if not GRAPH_NPZ.exists():
            raise FileNotFoundError(f"Integrated India routing graph missing: {GRAPH_NPZ}")
        self.weather_service = weather_service

        g = np.load(GRAPH_NPZ)
        self.node_osm_id = g["node_osm_id"]
        self.node_lat = g["node_lat"].astype(np.float64)
        self.node_lon = g["node_lon"].astype(np.float64)
        self.indptr = g["indptr"]
        self.indices = g["indices"]
        self.edge_id = g["edge_id"]
        self.length_m = g["length_m"].astype(np.float64)
        self.travel_min = g["travel_min"].astype(np.float64)
        self.static_risk = g["static_risk"].astype(np.float64)
        self.accident_risk = g["accident_risk"].astype(np.float64)
        self.default_weather_risk = g["weather_risk"].astype(np.float64)
        self.matched_grid_id = g["matched_grid_id"].astype(np.int32)
        self.is_reversed = g["is_reversed"]

        self.n_nodes = len(self.node_osm_id)
        self.n_directed_edges = len(self.indices)

        # Restrict node snapping to the largest weakly connected component (mainland India)
        base_csr = sparse.csr_matrix(
            (self.length_m, self.indices, self.indptr),
            shape=(self.n_nodes, self.n_nodes),
        )
        _, labels = connected_components(base_csr, directed=False, return_labels=True)
        counts = np.bincount(labels)
        main_label = int(np.argmax(counts))
        self.main_node_indices = np.flatnonzero(labels == main_label)

        main_xyz = latlon_to_ecef_unit(
            self.node_lat[self.main_node_indices],
            self.node_lon[self.main_node_indices],
        )
        self.node_tree = cKDTree(main_xyz)

    def get_network_stats(self) -> dict:
        return {
            "total_nodes": int(self.n_nodes),
            "mainland_connected_nodes": int(len(self.main_node_indices)),
            "directed_edges": int(self.n_directed_edges),
            "total_directed_km": round(float(self.length_m.sum() / 1000.0), 1),
            "mean_static_risk": round(float(self.static_risk.mean()), 2),
            "mean_accident_risk_all_edges": round(float(self.accident_risk.mean()), 2),
        }

    def snap_to_network(self, lat: float, lon: float) -> tuple[int, float]:
        pt_xyz = latlon_to_ecef_unit(np.array([lat]), np.array([lon]))
        chord_d, tree_pos = self.node_tree.query(pt_xyz, k=1)
        node_idx = int(self.main_node_indices[int(tree_pos[0])])
        dist_km = float(chord_to_km(chord_d)[0])
        return node_idx, round(dist_km, 2)

    def _find_csr_edge_pos(self, u_idx: int, v_idx: int) -> int:
        start = int(self.indptr[u_idx])
        end = int(self.indptr[u_idx + 1])
        row_cols = self.indices[start:end]
        offset = int(np.searchsorted(row_cols, v_idx))
        if start + offset >= end or row_cols[offset] != v_idx:
            raise ValueError(f"Edge ({u_idx} -> {v_idx}) not found in CSR graph.")
        return start + offset

    def _reconstruct_edge_positions(self, predecessors: np.ndarray, src: int, dst: int) -> list[int]:
        if src == dst:
            return []
        if predecessors[dst] < 0:
            raise ValueError("No drivable path exists between the selected origin and destination.")
        nodes = []
        cur = dst
        while cur != src:
            nodes.append(cur)
            cur = int(predecessors[cur])
            if cur < 0:
                raise ValueError("Path reconstruction failed before reaching origin.")
        nodes.append(src)
        nodes.reverse()
        return [self._find_csr_edge_pos(nodes[i], nodes[i + 1]) for i in range(len(nodes) - 1)]

    def _fetch_edge_metadata(self, unique_edge_ids: list[int]) -> dict[int, dict]:
        if not unique_edge_ids:
            return {}
        table = pq.read_table(
            EDGES_PARQUET,
            columns=["edge_id", "highway", "name", "ref", "polyline_json"],
            filters=[("edge_id", "in", unique_edge_ids)],
        )
        df = table.to_pandas()

        acc_map: dict[int, int] = {}
        if ACC_PARQUET.exists():
            acc_tbl = pq.read_table(
                ACC_PARQUET,
                columns=["edge_id", "accident_count"],
                filters=[("edge_id", "in", unique_edge_ids)],
            )
            acc_df = acc_tbl.to_pandas()
            acc_map = dict(zip(acc_df["edge_id"].astype(int), acc_df["accident_count"].astype(int)))

        meta: dict[int, dict] = {}
        for row in df.itertuples(index=False):
            eid = int(row.edge_id)
            meta[eid] = {
                "highway": str(row.highway),
                "name": None if pd.isna(row.name) else str(row.name),
                "ref": None if pd.isna(row.ref) else str(row.ref),
                "poly": json.loads(row.polyline_json),
                "accident_count": acc_map.get(eid, 0),
            }
        return meta

    def _build_route_option(
        self,
        route_type: str,
        label: str,
        edge_positions: list[int],
        edge_meta: dict[int, dict],
        edge_weather: np.ndarray,
        edge_final: np.ndarray,
    ) -> RouteOption:
        pos_arr = np.asarray(edge_positions, dtype=np.int64)
        lens = self.length_m[pos_arr]
        times = self.travel_min[pos_arr]
        total_len_m = float(lens.sum())
        total_time_min = float(times.sum())

        weights = lens / max(total_len_m, 1.0)
        avg_static = float(np.sum(self.static_risk[pos_arr] * weights))
        avg_acc = float(np.sum(self.accident_risk[pos_arr] * weights))
        avg_weather = float(np.sum(edge_weather[pos_arr] * weights))
        avg_final = float(np.sum(edge_final[pos_arr] * weights))
        max_seg_risk = float(edge_final[pos_arr].max()) if len(pos_arr) else 0.0

        coords: list[list[float]] = []
        seg_summaries: list[RouteSegmentSummary] = []

        for p in edge_positions:
            eid = int(self.edge_id[p])
            m = edge_meta.get(eid)
            if m:
                poly = list(m["poly"])
                if self.is_reversed[p] == 1:
                    poly.reverse()
                if coords and poly and coords[-1] == poly[0]:
                    coords.extend(poly[1:])
                else:
                    coords.extend(poly)

                seg_summaries.append(
                    RouteSegmentSummary(
                        edge_id=eid,
                        name=m["name"],
                        ref=m["ref"],
                        highway=m["highway"],
                        length_km=round(float(self.length_m[p]) / 1000.0, 3),
                        static_risk=round(float(self.static_risk[p]), 2),
                        accident_risk=round(float(self.accident_risk[p]), 2),
                        weather_risk=round(float(edge_weather[p]), 2),
                        final_risk=round(float(edge_final[p]), 2),
                        accident_count=m["accident_count"],
                    )
                )

        # Downsample very long cross-country polylines for snappy frontend Leaflet rendering
        if len(coords) > 2500:
            step = max(1, len(coords) // 2500)
            coords = coords[::step] + ([coords[-1]] if coords[-1] != coords[::step][-1] else [])

        top_risk = sorted(seg_summaries, key=lambda s: s.final_risk, reverse=True)[:8]

        return RouteOption(
            route_type=route_type,  # type: ignore[arg-type]
            label=label,
            distance_km=round(total_len_m / 1000.0, 2),
            travel_time_min=round(total_time_min, 1),
            edge_count=len(edge_positions),
            node_count=len(edge_positions) + 1,
            risk_breakdown=RiskBreakdown(
                static_risk=round(avg_static, 2),
                accident_risk=round(avg_acc, 2),
                weather_risk=round(avg_weather, 2),
                final_risk=round(avg_final, 2),
                max_segment_risk=round(max_seg_risk, 2),
            ),
            coordinates=coords,
            segment_risks=[round(float(edge_final[p]), 2) for p in edge_positions[:300]],
            top_risk_segments=top_risk,
        )

    def calculate_routes(self, req: RouteRequest) -> RouteResponse:
        src_idx, src_snap_km = self.snap_to_network(req.origin.lat, req.origin.lon)
        dst_idx, dst_snap_km = self.snap_to_network(req.destination.lat, req.destination.lon)

        if src_idx == dst_idx:
            raise ValueError("Origin and destination snapped to the same road node. Select points farther apart.")

        resolved_ts, grid_weather_vec = self.weather_service.get_grid_weather_vector(req.timestamp)
        edge_weather = (
            grid_weather_vec[self.matched_grid_id]
            if req.use_dynamic_weather
            else np.zeros(self.n_directed_edges, dtype=np.float64)
        )
        edge_acc = (
            self.accident_risk
            if req.use_accident_risk
            else np.zeros(self.n_directed_edges, dtype=np.float64)
        )

        edge_final = np.clip(
            W_STATIC * self.static_risk + W_ACCIDENT * edge_acc + W_WEATHER * edge_weather,
            0.0,
            100.0,
        )

        # 1. Shortest distance cost (pure km; may traverse slower local roads)
        w_shortest = self.length_m
        # 2. Safest route cost: strong linear + quadratic risk sensitivity
        risk_ratio = edge_final / 100.0
        w_safest = self.length_m * (0.20 + 6.0 * risk_ratio + 15.0 * (risk_ratio ** 2))
        # 3. Balanced route cost: travel time moderated by composite risk
        w_balanced = self.travel_min * (1.0 + 1.6 * risk_ratio)

        mode_specs = [
            ("shortest", "Shortest Distance (Min km)", w_shortest),
            ("safest", "Safest Route (Min Risk)", w_safest),
            ("balanced", "Balanced Route (Highway + Safety)", w_balanced),
        ]

        edge_pos_by_mode: dict[str, list[int]] = {}
        all_edge_ids: set[int] = set()

        for mode_key, _, weights in mode_specs:
            csr = sparse.csr_matrix(
                (weights, self.indices, self.indptr),
                shape=(self.n_nodes, self.n_nodes),
            )
            _, preds = dijkstra(csr, directed=True, indices=src_idx, return_predecessors=True)
            epos = self._reconstruct_edge_positions(preds, src_idx, dst_idx)
            edge_pos_by_mode[mode_key] = epos
            all_edge_ids.update(int(self.edge_id[p]) for p in epos)

        edge_meta = self._fetch_edge_metadata(sorted(all_edge_ids))

        routes = [
            self._build_route_option(mode_key, label, edge_pos_by_mode[mode_key], edge_meta, edge_weather, edge_final)
            for mode_key, label, _ in mode_specs
        ]

        r_short, r_safe, r_bal = routes
        notes = []
        risk_diff = round(r_short.risk_breakdown.final_risk - r_safe.risk_breakdown.final_risk, 2)
        dist_diff = round(r_safe.distance_km - r_short.distance_km, 2)
        if risk_diff > 0:
            notes.append(
                f"Safest route lowers average composite risk by {risk_diff} points (+{dist_diff} km vs shortest)."
            )
        else:
            notes.append("Shortest and safest corridors closely align for this origin-destination pair.")

        notes.append(
            f"Balanced route covers {r_bal.distance_km} km along highway-preferred corridors with avg risk {r_bal.risk_breakdown.final_risk}/100."
        )

        return RouteResponse(
            origin_snapped=CoordinateInput(
                lat=round(float(self.node_lat[src_idx]), 6),
                lon=round(float(self.node_lon[src_idx]), 6),
                label=req.origin.label,
            ),
            destination_snapped=CoordinateInput(
                lat=round(float(self.node_lat[dst_idx]), 6),
                lon=round(float(self.node_lon[dst_idx]), 6),
                label=req.destination.label,
            ),
            origin_snap_km=src_snap_km,
            destination_snap_km=dst_snap_km,
            weather_timestamp=resolved_ts.strftime("%Y-%m-%dT%H:%M"),
            routes=routes,
            comparison_notes=notes,
        )
