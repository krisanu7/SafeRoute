const MODE_COLORS = {
  shortest: "#3b82f6",
  balanced: "#f59e0b",
  safest: "#10b981",
};

function SegmentRiskSparkline({ risks, color }) {
  if (!risks || risks.length < 2) return null;
  const w = 420;
  const h = 74;
  const maxVal = Math.max(40, ...risks);
  const pts = risks.map((val, i) => {
    const x = (i / (risks.length - 1)) * w;
    const y = h - 6 - ((val / maxVal) * (h - 14));
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const areaPts = `0,${h} ${pts.join(" ")} ${w},${h}`;

  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className="h-20 w-full overflow-visible"
      role="img"
      aria-label="Route segment risk profile sparkline"
    >
      <defs>
        <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.35" />
          <stop offset="100%" stopColor={color} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <polygon points={areaPts} fill="url(#sparkFill)" />
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="2.2"
        strokeLinejoin="round"
        strokeLinecap="round"
        points={pts.join(" ")}
      />
    </svg>
  );
}

export default function RouteComparison({
  routeData,
  activeRouteType,
  onSelectRoute,
}) {
  if (!routeData) {
    return (
      <div className="app-card rounded-xl p-6 text-sm text-sub">
        Calculating initial India-wide route comparison... Pick any two cities or click the map to compare Shortest, Safest, and Balanced corridors.
      </div>
    );
  }

  const activeRoute =
    routeData.routes.find((r) => r.route_type === activeRouteType) || routeData.routes[0];

  return (
    <div className="space-y-4">
      {/* Visual Risk DNA Comparison + Route Sparkline */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Stacked / Component Risk Comparison Bars */}
        <div className="app-card rounded-xl p-4 lg:col-span-6">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-sub">
            Risk DNA Across Route Options (0–100 Scale)
          </h3>
          <div className="mt-3 space-y-3">
            {routeData.routes.map((r) => {
              const rb = r.risk_breakdown;
              const isSelected = r.route_type === activeRoute.route_type;
              return (
                <button
                  key={r.route_type}
                  type="button"
                  onClick={() => onSelectRoute(r.route_type)}
                  className={`w-full rounded-xl border p-3 text-left transition ${
                    isSelected
                      ? "border-sky-500 bg-sky-500/5"
                      : "border-hairline hover:bg-sky-500/5"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 font-semibold">
                      <span
                        className="inline-block h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: MODE_COLORS[r.route_type] }}
                      />
                      {r.label}
                    </span>
                    <span className="font-mono font-bold">
                      {rb.final_risk} / 100 · {r.distance_km} km
                    </span>
                  </div>
                  {/* Tri-component bar */}
                  <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                    <div>
                      <div className="flex justify-between text-sub">
                        <span>Static</span>
                        <span>{rb.static_risk}</span>
                      </div>
                      <div className="app-muted mt-1 h-1.5 overflow-hidden rounded-full">
                        <div
                          className="h-full rounded-full bg-sky-500"
                          style={{ width: `${Math.min(100, rb.static_risk)}%` }}
                        />
                      </div>
                    </div>
                    <div>
                      <div className="flex justify-between text-sub">
                        <span>Accident</span>
                        <span>{rb.accident_risk}</span>
                      </div>
                      <div className="app-muted mt-1 h-1.5 overflow-hidden rounded-full">
                        <div
                          className="h-full rounded-full bg-rose-500"
                          style={{ width: `${Math.min(100, rb.accident_risk)}%` }}
                        />
                      </div>
                    </div>
                    <div>
                      <div className="flex justify-between text-sub">
                        <span>Weather</span>
                        <span>{rb.weather_risk}</span>
                      </div>
                      <div className="app-muted mt-1 h-1.5 overflow-hidden rounded-full">
                        <div
                          className="h-full rounded-full bg-amber-500"
                          style={{ width: `${Math.min(100, rb.weather_risk)}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Segment Risk Sparkline & Notes */}
        <div className="app-card flex flex-col justify-between rounded-xl p-4 lg:col-span-6">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-sub">
                Corridor Risk Profile — {activeRoute.label}
              </h3>
              <span className="app-muted rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                Peak Segment: {activeRoute.risk_breakdown.max_segment_risk}/100
              </span>
            </div>
            <div className="mt-3">
              <SegmentRiskSparkline
                risks={activeRoute.segment_risks}
                color={MODE_COLORS[activeRoute.route_type] || "#10b981"}
              />
            </div>
            <div className="mt-1 flex justify-between text-[10px] text-sub">
              <span>Origin ({routeData.origin_snapped.label || "Start"})</span>
              <span>{activeRoute.edge_count} highway segments</span>
              <span>Destination ({routeData.destination_snapped.label || "End"})</span>
            </div>
          </div>

          <div className="app-muted mt-3 space-y-1 rounded-xl p-3 text-xs">
            {routeData.comparison_notes?.map((n, i) => (
              <div key={i}>• {n}</div>
            ))}
            <div className="text-[11px] text-sub">
              Evaluated at <strong>{routeData.weather_timestamp} IST</strong> · Snapped{" "}
              {routeData.origin_snap_km} km (origin) / {routeData.destination_snap_km} km (dest).
            </div>
          </div>
        </div>
      </div>

      {/* Top Risk Segments Table */}
      {activeRoute?.top_risk_segments?.length > 0 && (
        <div className="app-card rounded-xl p-4">
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="top-segments-caption"
            className="table-wrapper"
          >
            <table className="text-left text-xs">
              <caption
                id="top-segments-caption"
                className="mb-2 text-left text-xs font-semibold uppercase tracking-wider text-sub"
              >
                Highest-Risk Highway Segments on {activeRoute.label}
              </caption>
              <thead>
                <tr className="border-b border-hairline">
                  <th className="px-3 py-2">Road / NH Ref</th>
                  <th className="px-3 py-2">Class</th>
                  <th className="px-3 py-2">Length</th>
                  <th className="px-3 py-2">Crashes</th>
                  <th className="px-3 py-2">Static</th>
                  <th className="px-3 py-2">Accident</th>
                  <th className="px-3 py-2">Weather</th>
                  <th className="px-3 py-2">Final Risk</th>
                </tr>
              </thead>
              <tbody>
                {activeRoute.top_risk_segments.map((seg) => (
                  <tr key={seg.edge_id} className="border-b border-hairline">
                    <th className="px-3 py-2 font-semibold">
                      {seg.ref || seg.name || `Segment #${seg.edge_id}`}
                    </th>
                    <td className="px-3 py-2">{seg.highway}</td>
                    <td className="px-3 py-2">{seg.length_km} km</td>
                    <td className="px-3 py-2">{seg.accident_count}</td>
                    <td className="px-3 py-2">{seg.static_risk}</td>
                    <td className="px-3 py-2">{seg.accident_risk}</td>
                    <td className="px-3 py-2">{seg.weather_risk}</td>
                    <td className="px-3 py-2 font-bold text-amber-500">{seg.final_risk}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
