export default function WeatherDashboard({
  originWeather,
  destinationWeather,
  regions,
  selectedTimestamp,
  timestamps,
  onTimestampChange,
  showWeatherLayer,
  onToggleWeatherLayer,
}) {
  return (
    <div className="space-y-4">
      <div className="app-card flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
        <div>
          <h3 className="text-sm font-semibold">
            India-Wide 362-Grid Weather Telemetry
          </h3>
          <p className="text-xs text-sub">
            2,280 hourly observations (6.5&deg;N–37.5&deg;N) covering Himalayan, Northern, Northeastern, Coastal &amp; Peninsular grids.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs">
            <span className="font-medium text-sub">Hour:</span>
            <select
              value={selectedTimestamp}
              onChange={(e) => onTimestampChange(e.target.value)}
              className="rounded-lg border border-hairline bg-transparent px-2.5 py-1.5 text-xs"
            >
              <option value="latest">Latest Available</option>
              {timestamps.map((ts) => (
                <option key={ts} value={ts}>
                  {ts.replace("T", " ")} IST
                </option>
              ))}
            </select>
          </label>
          <label className="flex cursor-pointer items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={showWeatherLayer}
              onChange={(e) => onToggleWeatherLayer(e.target.checked)}
            />
            Show Weather Grid on Map
          </label>
        </div>
      </div>

      {/* Origin & Destination Live Snapshots */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {[
          { title: "Origin Weather Conditions", data: originWeather },
          { title: "Destination Weather Conditions", data: destinationWeather },
        ].map(({ title, data }) => (
          <div key={title} className="app-card rounded-xl p-4">
            <div className="flex items-center justify-between gap-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-sub">
                {title}
              </h4>
              {data && (
                <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-sky-500">
                  Risk {data.weather_risk_score}/100 ({data.weather_risk_level})
                </span>
              )}
            </div>
            {data ? (
              <div className="mt-3 grid grid-cols-3 gap-3 text-xs">
                <div>
                  <span className="text-[11px] text-sub">Region</span>
                  <div className="font-semibold">{data.region}</div>
                </div>
                <div>
                  <span className="text-[11px] text-sub">Temperature</span>
                  <div className="font-semibold">{data.temperature_2m} &deg;C</div>
                </div>
                <div>
                  <span className="text-[11px] text-sub">Visibility</span>
                  <div className="font-semibold">{Math.round(data.visibility)} m</div>
                </div>
                <div>
                  <span className="text-[11px] text-sub">Precipitation</span>
                  <div className="font-semibold">{data.precipitation} mm</div>
                </div>
                <div>
                  <span className="text-[11px] text-sub">Wind / Gusts</span>
                  <div className="font-semibold">
                    {data.wind_speed_10m} / {data.wind_gusts_10m} km/h
                  </div>
                </div>
                <div>
                  <span className="text-[11px] text-sub">Seasonal P90</span>
                  <div className="font-semibold">{data.seasonal_p90_risk}/100</div>
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-sub">Loading weather telemetry...</p>
            )}
          </div>
        ))}
      </div>

      {/* Regional Risk Table */}
      <div className="app-card rounded-xl p-4">
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="regional-weather-caption"
          className="table-wrapper"
        >
          <table className="text-left text-xs">
            <caption
              id="regional-weather-caption"
              className="mb-2 text-left text-xs font-semibold uppercase tracking-wider text-sub"
            >
              13-Region India Weather Hazard Profile
            </caption>
            <thead>
              <tr className="border-b border-hairline">
                <th className="px-3 py-2">Region</th>
                <th className="px-3 py-2">Grids</th>
                <th className="px-3 py-2">Mean Risk</th>
                <th className="px-3 py-2">P90 Hazard</th>
                <th className="px-3 py-2">Fog Hours %</th>
                <th className="px-3 py-2">Morning Fog</th>
                <th className="px-3 py-2">Min Visibility</th>
                <th className="px-3 py-2">Mean Temp</th>
              </tr>
            </thead>
            <tbody>
              {regions.map((r) => (
                <tr key={r.region} className="border-b border-hairline">
                  <th className="px-3 py-2 font-semibold">{r.region}</th>
                  <td className="px-3 py-2">{r.grid_points}</td>
                  <td className="px-3 py-2">{r.mean_weather_risk}</td>
                  <td className="px-3 py-2">
                    <div className="flex items-center gap-2">
                      <span className="w-10 font-semibold">{r.p90_weather_risk}</span>
                      <div className="app-muted h-1.5 w-20 overflow-hidden rounded-full">
                        <div
                          className="h-full rounded-full bg-amber-500"
                          style={{ width: `${Math.min(100, r.p90_weather_risk)}%` }}
                        />
                      </div>
                    </div>
                  </td>
                  <td className="px-3 py-2">{r.fog_hours_pct}%</td>
                  <td className="px-3 py-2">{r.morning_fog_window_risk}</td>
                  <td className="px-3 py-2">{Math.round(r.min_visibility_m)} m</td>
                  <td className="px-3 py-2">{r.mean_temp_c} &deg;C</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
