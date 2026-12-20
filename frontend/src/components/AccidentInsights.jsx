import { Crosshair } from "lucide-react";

export default function AccidentInsights({
  summary,
  hotspots,
  showAccidentLayer,
  onToggleAccidentLayer,
  onFocusHotspot,
}) {
  return (
    <div className="space-y-4">
      <div className="app-card flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
        <div>
          <h3 className="text-sm font-semibold">
            Validated India Accident Intelligence &amp; Road Hotspots
          </h3>
          <p className="text-xs text-sub">
            {summary?.data_note || "Loading validated accident metrics..."}
          </p>
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-xs font-medium">
          <input
            type="checkbox"
            checked={showAccidentLayer}
            onChange={(e) => onToggleAccidentLayer(e.target.checked)}
          />
          Show Accident Clusters on Map
        </label>
      </div>

      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          <div className="app-card rounded-xl p-3">
            <div className="text-[11px] text-sub">India-Land Records</div>
            <div className="text-lg font-bold">
              {summary.total_validated_accidents.toLocaleString()}
            </div>
          </div>
          <div className="app-card rounded-xl p-3">
            <div className="text-[11px] text-sub">Total Casualties</div>
            <div className="text-lg font-bold">
              {summary.total_casualties.toLocaleString()}
            </div>
          </div>
          <div className="app-card rounded-xl p-3">
            <div className="text-[11px] text-rose-500">Fatal (Code 1)</div>
            <div className="text-lg font-bold">{summary.fatal_count.toLocaleString()}</div>
          </div>
          <div className="app-card rounded-xl p-3">
            <div className="text-[11px] text-amber-500">Serious (Code 2)</div>
            <div className="text-lg font-bold">{summary.serious_count.toLocaleString()}</div>
          </div>
          <div className="app-card rounded-xl p-3">
            <div className="text-[11px] text-sky-500">Slight (Code 3)</div>
            <div className="text-lg font-bold">{summary.slight_count.toLocaleString()}</div>
          </div>
        </div>
      )}

      <div className="app-card rounded-xl p-4">
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="accident-hotspots-caption"
          className="table-wrapper"
        >
          <table className="text-left text-xs">
            <caption
              id="accident-hotspots-caption"
              className="mb-2 text-left text-xs font-semibold uppercase tracking-wider text-sub"
            >
              Top India Road Hotspots (Click Locate to fly map to segment)
            </caption>
            <thead>
              <tr className="border-b border-hairline">
                <th className="px-3 py-2">Road / Highway</th>
                <th className="px-3 py-2">Class</th>
                <th className="px-3 py-2">Coordinates</th>
                <th className="px-3 py-2">Accidents</th>
                <th className="px-3 py-2">Fatal</th>
                <th className="px-3 py-2">Serious</th>
                <th className="px-3 py-2">Risk Score</th>
                <th className="px-3 py-2">Inspect</th>
              </tr>
            </thead>
            <tbody>
              {hotspots.map((h) => (
                <tr key={h.edge_id} className="border-b border-hairline">
                  <th className="px-3 py-2 font-semibold">
                    {h.ref || h.name || `Segment #${h.edge_id}`}
                  </th>
                  <td className="px-3 py-2">{h.highway}</td>
                  <td className="px-3 py-2 font-mono text-[11px]">
                    {Number(h.mid_lat).toFixed(3)}, {Number(h.mid_lon).toFixed(3)}
                  </td>
                  <td className="px-3 py-2 font-semibold">{h.accident_count}</td>
                  <td className="px-3 py-2 text-rose-500">{h.fatal_count}</td>
                  <td className="px-3 py-2 text-amber-500">{h.serious_count}</td>
                  <td className="px-3 py-2 font-bold">{h.accident_risk_score}</td>
                  <td className="px-3 py-2">
                    <button
                      type="button"
                      onClick={() =>
                        onFocusHotspot({
                          lat: Number(h.mid_lat),
                          lon: Number(h.mid_lon),
                          zoom: 13,
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-md bg-rose-500/15 px-2 py-1 text-[11px] font-medium text-rose-500 hover:bg-rose-500/25"
                    >
                      <Crosshair className="h-3 w-3" />
                      Locate
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
