import { useEffect, useRef } from "react";
import L from "leaflet";

const OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION = "&copy; OpenStreetMap contributors";

const ROUTE_STYLES = {
  shortest: { color: "#3b82f6", glow: "rgba(59,130,246,0.28)", weight: 4, dashArray: "8 6" },
  balanced: { color: "#f59e0b", glow: "rgba(245,158,11,0.28)", weight: 5, dashArray: null },
  safest: { color: "#10b981", glow: "rgba(16,185,129,0.34)", weight: 5.5, dashArray: null },
};

function weatherRiskColor(score) {
  if (score >= 60) return "#ef4444";
  if (score >= 35) return "#f59e0b";
  if (score >= 15) return "#38bdf8";
  return "#10b981";
}

export default function IndiaMap({
  theme,
  origin,
  destination,
  locationAccuracyM,
  clickMode,
  onMapSelect,
  routes,
  activeRouteType,
  showWeatherLayer,
  weatherPoints,
  showAccidentLayer,
  accidentClusters,
  focusPoint,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const layersRef = useRef({
    routes: null,
    markers: null,
    weather: null,
    accidents: null,
  });

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [22.3, 80.5],
      zoom: 5,
      minZoom: 4,
      maxZoom: 18,
      zoomControl: false,
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    tileRef.current = L.tileLayer(OSM_TILE_URL, {
      attribution: OSM_ATTRIBUTION,
      maxZoom: 19,
    }).addTo(map);

    layersRef.current.weather = L.layerGroup().addTo(map);
    layersRef.current.accidents = L.layerGroup().addTo(map);
    layersRef.current.routes = L.layerGroup().addTo(map);
    layersRef.current.markers = L.layerGroup().addTo(map);

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      tileRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const handleClick = (e) => {
      if (!clickMode) return;
      onMapSelect(clickMode, {
        lat: Number(e.latlng.lat.toFixed(5)),
        lon: Number(e.latlng.lng.toFixed(5)),
        label: `Map Pin (${e.latlng.lat.toFixed(3)}, ${e.latlng.lng.toFixed(3)})`,
      });
    };
    map.on("click", handleClick);
    return () => map.off("click", handleClick);
  }, [clickMode, onMapSelect]);

  // Fly to focused hotspot / city when requested
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusPoint) return;
    map.flyTo([focusPoint.lat, focusPoint.lon], focusPoint.zoom || 10, {
      duration: 0.9,
    });
  }, [focusPoint]);

  // Origin & Destination markers
  useEffect(() => {
    const group = layersRef.current.markers;
    if (!group) return;
    group.clearLayers();

    if (origin?.lat && origin?.lon) {
      if (locationAccuracyM && locationAccuracyM > 500) {
        L.circle([origin.lat, origin.lon], {
          radius: Math.min(locationAccuracyM, 30000),
          color: "#0ea5e9",
          weight: 1,
          dashArray: "4 4",
          fillColor: "#0ea5e9",
          fillOpacity: 0.08,
        }).addTo(group);
      }
      L.circleMarker([origin.lat, origin.lon], {
        radius: 14,
        color: "transparent",
        fillColor: "#0ea5e9",
        fillOpacity: 0.22,
      }).addTo(group);
      L.circleMarker([origin.lat, origin.lon], {
        radius: 7,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#0ea5e9",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Origin:</strong> ${origin.label || `${origin.lat}, ${origin.lon}`}`)
        .addTo(group);
    }

    if (destination?.lat && destination?.lon) {
      L.circleMarker([destination.lat, destination.lon], {
        radius: 14,
        color: "transparent",
        fillColor: "#f43f5e",
        fillOpacity: 0.22,
      }).addTo(group);
      L.circleMarker([destination.lat, destination.lon], {
        radius: 7,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#f43f5e",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>Destination:</strong> ${destination.label || `${destination.lat}, ${destination.lon}`}`
        )
        .addTo(group);
    }
  }, [origin, destination, locationAccuracyM]);

  // Glowing dual-stroke route polylines
  useEffect(() => {
    const group = layersRef.current.routes;
    const map = mapRef.current;
    if (!group || !map) return;
    group.clearLayers();
    if (!routes || routes.length === 0) return;

    const ordered = [...routes].sort((a, b) =>
      a.route_type === activeRouteType ? 1 : b.route_type === activeRouteType ? -1 : 0
    );

    const allBounds = [];
    for (const r of ordered) {
      if (!r.coordinates || r.coordinates.length === 0) continue;
      const st = ROUTE_STYLES[r.route_type] || ROUTE_STYLES.shortest;
      const isActive = !activeRouteType || r.route_type === activeRouteType;

      if (isActive) {
        L.polyline(r.coordinates, {
          color: st.glow,
          weight: st.weight + 9,
          opacity: 1,
          lineCap: "round",
          lineJoin: "round",
        }).addTo(group);
      }

      L.polyline(r.coordinates, {
        color: st.color,
        weight: isActive ? st.weight + 1 : st.weight - 1,
        opacity: isActive ? 0.96 : 0.42,
        dashArray: st.dashArray,
        lineCap: "round",
        lineJoin: "round",
      })
        .bindPopup(
          `<div style="font-size:12px">
            <strong>${r.label}</strong><br/>
            Distance: <strong>${r.distance_km} km</strong><br/>
            Composite Risk: <strong>${r.risk_breakdown.final_risk}/100</strong>
          </div>`
        )
        .addTo(group);

      allBounds.push(...r.coordinates);
    }

    if (allBounds.length > 0) {
      map.fitBounds(L.latLngBounds(allBounds), {
        paddingTopLeft: [420, 75],
        paddingBottomRight: [40, 110],
      });
    }
  }, [routes, activeRouteType]);

  // 362-point India weather radar layer
  useEffect(() => {
    const group = layersRef.current.weather;
    if (!group) return;
    group.clearLayers();
    if (!showWeatherLayer || !weatherPoints?.length) return;

    for (const pt of weatherPoints) {
      L.circleMarker([pt.grid_latitude, pt.grid_longitude], {
        radius: 5.5,
        color: theme === "dark" ? "#0f172a" : "#ffffff",
        weight: 1,
        fillColor: weatherRiskColor(pt.weather_risk_score),
        fillOpacity: 0.72,
      })
        .bindPopup(
          `<div style="font-size:12px">
            <strong>${pt.region}</strong> (${pt.grid_latitude}, ${pt.grid_longitude})<br/>
            Weather Risk: <strong>${pt.weather_risk_score}/100</strong> (${pt.weather_risk_level})<br/>
            Temp: ${pt.temperature_2m} &deg;C | Visibility: ${Math.round(pt.visibility)} m<br/>
            Precip: ${pt.precipitation} mm | Wind: ${pt.wind_speed_10m} km/h
          </div>`
        )
        .addTo(group);
    }
  }, [showWeatherLayer, weatherPoints, theme]);

  // Accident cluster bubbles
  useEffect(() => {
    const group = layersRef.current.accidents;
    if (!group) return;
    group.clearLayers();
    if (!showAccidentLayer || !accidentClusters?.length) return;

    for (const c of accidentClusters) {
      const r = Math.min(20, Math.max(5, Math.sqrt(c.accident_count) * 0.34));
      L.circleMarker([c.lat, c.lon], {
        radius: r,
        color: "#fb7185",
        weight: 1,
        fillColor: "#e11d48",
        fillOpacity: 0.42,
      })
        .bindPopup(
          `<div style="font-size:12px">
            <strong>Accident Hotspot Cluster</strong><br/>
            Crashes: <strong>${c.accident_count}</strong><br/>
            Fatal: ${c.fatal_count} | Serious: ${c.serious_count}<br/>
            Casualties: ${c.total_casualties}
          </div>`
        )
        .addTo(group);
    }
  }, [showAccidentLayer, accidentClusters]);

  return (
    <div className={`relative h-full w-full overflow-hidden ${theme === "dark" ? "map-theme-dark" : ""}`}>
      <div ref={containerRef} className="h-full w-full" />
      {clickMode && (
        <div className="pointer-events-none absolute top-20 left-1/2 z-[600] -translate-x-1/2 rounded-full bg-slate-950/90 px-5 py-2 text-xs font-semibold text-white shadow-xl ring-1 ring-sky-400/40">
          Click anywhere on India map to pin {clickMode === "origin" ? "Origin" : "Destination"}
        </div>
      )}
    </div>
  );
}
