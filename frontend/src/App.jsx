import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  CloudRain,
  Compass,
  MapPin,
  Monitor,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Route,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { api } from "./api/client";
import { useColorScheme } from "./hooks/useColorScheme";
import IndiaMap from "./components/IndiaMap";
import CityCombobox from "./components/CityCombobox";
import RouteComparison from "./components/RouteComparison";
import WeatherDashboard from "./components/WeatherDashboard";
import AccidentInsights from "./components/AccidentInsights";

const SAVED_LOC_KEY = "saferoute_saved_location";

function loadSavedLocation() {
  try {
    const raw = localStorage.getItem(SAVED_LOC_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (
      typeof parsed?.lat === "number" &&
      typeof parsed?.lon === "number" &&
      parsed.lat >= 6 &&
      parsed.lat <= 38 &&
      parsed.lon >= 68 &&
      parsed.lon <= 98
    ) {
      return parsed;
    }
  } catch {
    // ignore
  }
  return null;
}

const CORRIDOR_PRESETS = [
  {
    id: "del-jai",
    label: "Delhi → Jaipur",
    origin: { name: "New Delhi", state: "Delhi", lat: 28.6139, lon: 77.209, label: "New Delhi, Delhi" },
    destination: { name: "Jaipur", state: "Rajasthan", lat: 26.9124, lon: 75.7873, label: "Jaipur, Rajasthan" },
  },
  {
    id: "mum-pun",
    label: "Mumbai → Pune",
    origin: { name: "Mumbai", state: "Maharashtra", lat: 19.076, lon: 72.8777, label: "Mumbai, Maharashtra" },
    destination: { name: "Pune", state: "Maharashtra", lat: 18.5204, lon: 73.8567, label: "Pune, Maharashtra" },
  },
  {
    id: "guw-shl",
    label: "Guwahati → Shillong",
    origin: { name: "Guwahati", state: "Assam", lat: 26.1445, lon: 91.7362, label: "Guwahati, Assam" },
    destination: { name: "Shillong", state: "Meghalaya", lat: 25.5788, lon: 91.8933, label: "Shillong, Meghalaya" },
  },
  {
    id: "chd-sml",
    label: "Chandigarh → Shimla",
    origin: { name: "Chandigarh", state: "Chandigarh", lat: 30.7333, lon: 76.7794, label: "Chandigarh, Chandigarh" },
    destination: { name: "Shimla", state: "Himachal Pradesh", lat: 31.1048, lon: 77.1734, label: "Shimla, Himachal Pradesh" },
  },
  {
    id: "blr-maa",
    label: "Bengaluru → Chennai",
    origin: { name: "Bengaluru", state: "Karnataka", lat: 12.9716, lon: 77.5946, label: "Bengaluru, Karnataka" },
    destination: { name: "Chennai", state: "Tamil Nadu", lat: 13.0827, lon: 80.2707, label: "Chennai, Tamil Nadu" },
  },
  {
    id: "brp-garia",
    label: "Baruipur → Kavi Subhash",
    origin: { name: "Baruipur Junction", state: "West Bengal", lat: 22.3661, lon: 88.4314, label: "Baruipur Junction, West Bengal" },
    destination: { name: "Kavi Subhash Metro", state: "West Bengal", lat: 22.4722, lon: 88.3979, label: "Kavi Subhash Metro, Kolkata" },
  },
];

const ROUTE_BADGE = {
  shortest: "text-blue-500 border-blue-500/30 bg-blue-500/10",
  safest: "text-emerald-500 border-emerald-500/30 bg-emerald-500/10",
  balanced: "text-amber-500 border-amber-500/30 bg-amber-500/10",
};

const ROUTE_HINT = {
  shortest: "Min distance (may use slower local roads)",
  safest: "Lowest cumulative road & weather risk",
  balanced: "Highway-preferred corridor balancing distance & safety",
};

export default function App() {
  const { preference, resolvedTheme, setThemePreference } = useColorScheme();
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);
  const themeMenuRef = useRef(null);

  const [dockOpen, setDockOpen] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [cities, setCities] = useState([]);
  const [overview, setOverview] = useState(null);
  const [origin, setOrigin] = useState(CORRIDOR_PRESETS[0].origin);
  const [destination, setDestination] = useState(CORRIDOR_PRESETS[0].destination);
  const [clickMode, setClickMode] = useState(null);
  const [locatingTarget, setLocatingTarget] = useState(null);
  const [locationNotice, setLocationNotice] = useState("");
  const [locationAccuracyM, setLocationAccuracyM] = useState(null);
  const [savedLocation, setSavedLocation] = useState(loadSavedLocation);
  const [focusPoint, setFocusPoint] = useState(null);

  const [useDynamicWeather, setUseDynamicWeather] = useState(true);
  const [useAccidentRisk, setUseAccidentRisk] = useState(true);
  const [selectedTimestamp, setSelectedTimestamp] = useState("latest");
  const [timestamps, setTimestamps] = useState([]);

  const [routeData, setRouteData] = useState(null);
  const [activeRouteType, setActiveRouteType] = useState("safest");
  const [loadingRoute, setLoadingRoute] = useState(false);
  const [routeError, setRouteError] = useState("");

  const [activeTab, setActiveTab] = useState("routes");
  const [showWeatherLayer, setShowWeatherLayer] = useState(false);
  const [weatherPoints, setWeatherPoints] = useState([]);
  const [weatherRegions, setWeatherRegions] = useState([]);
  const [originWeather, setOriginWeather] = useState(null);
  const [destWeather, setDestWeather] = useState(null);

  const [showAccidentLayer, setShowAccidentLayer] = useState(false);
  const [accidentSummary, setAccidentSummary] = useState(null);
  const [accidentClusters, setAccidentClusters] = useState([]);
  const [accidentHotspots, setAccidentHotspots] = useState([]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (themeMenuRef.current && !themeMenuRef.current.contains(e.target)) {
        setThemeMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const runRouteCalculation = useCallback(
    async (orig, dest, ts = selectedTimestamp, dynW = useDynamicWeather, accR = useAccidentRisk) => {
      setLoadingRoute(true);
      setRouteError("");
      try {
        const data = await api.calculateRoutes({
          origin: { lat: orig.lat, lon: orig.lon, label: orig.label },
          destination: { lat: dest.lat, lon: dest.lon, label: dest.label },
          timestamp: ts,
          use_dynamic_weather: dynW,
          use_accident_risk: accR,
        });
        setRouteData(data);
      } catch (err) {
        setRouteError(err.message);
      } finally {
        setLoadingRoute(false);
      }
    },
    [selectedTimestamp, useDynamicWeather, useAccidentRisk]
  );

  // Initial load + initial route showcase
  useEffect(() => {
    Promise.all([
      api.getCities(),
      api.getOverview(),
      api.getWeatherTimestamps(168),
      api.getWeatherRegions(),
      api.getAccidentSummary(),
      api.getAccidentHotspots(50),
    ])
      .then(([cRes, oRes, tRes, rRes, aSum, aHot]) => {
        setCities(cRes.cities || []);
        setOverview(oRes);
        setTimestamps(tRes.timestamps || []);
        setWeatherRegions(rRes.regions || []);
        setAccidentSummary(aSum);
        setAccidentHotspots(aHot.hotspots || []);
      })
      .catch((err) => setRouteError(`Backend connection warning: ${err.message}`));

    runRouteCalculation(CORRIDOR_PRESETS[0].origin, CORRIDOR_PRESETS[0].destination, "latest", true, true);
  }, []);

  useEffect(() => {
    if (!origin?.lat || !destination?.lat) return;
    api.getPointWeather(origin.lat, origin.lon, selectedTimestamp).then(setOriginWeather).catch(() => {});
    api.getPointWeather(destination.lat, destination.lon, selectedTimestamp).then(setDestWeather).catch(() => {});
  }, [origin, destination, selectedTimestamp]);

  useEffect(() => {
    if (!showWeatherLayer) return;
    api.getWeatherGrid(selectedTimestamp).then((res) => setWeatherPoints(res.points || [])).catch(() => {});
  }, [showWeatherLayer, selectedTimestamp]);

  useEffect(() => {
    if (!showAccidentLayer || accidentClusters.length > 0) return;
    api.getAccidentClusters().then((res) => setAccidentClusters(res.clusters || [])).catch(() => {});
  }, [showAccidentLayer, accidentClusters.length]);

  const handleMapSelect = useCallback((mode, coords) => {
    if (mode === "origin") {
      setOrigin(coords);
      setLocationAccuracyM(null);
      setLocationNotice("");
    } else {
      setDestination(coords);
    }
    setClickMode(null);
  }, []);

  const handleSaveOriginAsHome = useCallback(() => {
    if (!origin?.lat || !origin?.lon) return;
    const saved = {
      lat: Number(origin.lat.toFixed(5)),
      lon: Number(origin.lon.toFixed(5)),
      label: origin.label || `My Location (${origin.lat}, ${origin.lon})`,
    };
    try {
      localStorage.setItem(SAVED_LOC_KEY, JSON.stringify(saved));
    } catch {
      // ignore
    }
    setSavedLocation(saved);
    setLocationAccuracyM(null);
    setLocationNotice(`Saved "${saved.label}" as your Current Location pin.`);
  }, [origin]);

  const handleClearSavedPin = useCallback(() => {
    try {
      localStorage.removeItem(SAVED_LOC_KEY);
    } catch {
      // ignore
    }
    setSavedLocation(null);
    setLocationNotice("Cleared saved Current Location pin.");
  }, []);

  const handleUseCurrentLocation = useCallback(
    (target) => {
      if (!navigator.geolocation) {
        if (target === "origin" && savedLocation) {
          setOrigin(savedLocation);
          setFocusPoint({ lat: savedLocation.lat, lon: savedLocation.lon, zoom: 13, _ts: Date.now() });
          setLocationNotice("Browser geolocation unavailable; loaded your saved location.");
        } else {
          setRouteError("Geolocation is not supported by this browser.");
        }
        return;
      }

      setLocatingTarget(target);
      setRouteError("");
      setLocationNotice("");

      let bestPos = null;
      let settled = false;
      let watchId = null;
      let timerId = null;

      const finish = async (pos, err) => {
        if (settled) return;
        settled = true;
        if (watchId !== null) navigator.geolocation.clearWatch(watchId);
        if (timerId !== null) clearTimeout(timerId);

        if (!pos) {
          if (target === "origin" && savedLocation) {
            setOrigin(savedLocation);
            setFocusPoint({ lat: savedLocation.lat, lon: savedLocation.lon, zoom: 13, _ts: Date.now() });
            setLocationNotice("Live GPS blocked/unavailable; loaded your saved location.");
          } else {
            const msg =
              err?.code === 1
                ? "Location permission denied. Allow location access or use Map / Lat-Lon."
                : "Unable to retrieve current GPS location. Try Map or Lat/Lon.";
            setRouteError(msg);
          }
          setLocatingTarget(null);
          return;
        }

        const accM = Math.round(pos.coords.accuracy || 0);
        const lat = Number(pos.coords.latitude.toFixed(5));
        const lon = Number(pos.coords.longitude.toFixed(5));

        if (lat < 6.0 || lat > 38.0 || lon < 68.0 || lon > 98.0) {
          setRouteError(
            `Detected location (${lat}, ${lon}) is outside India bounds (6°–38°N, 68°–98°E).`
          );
          setLocatingTarget(null);
          return;
        }

        // Real mobile hardware GPS is typically <= 80m; desktop Windows ISP/Wi-Fi is > 80m and often km off.
        // If the user saved a precise pin, prefer it unless browser has a true hardware GPS fix (<= 80m).
        if (target === "origin" && accM > 80 && savedLocation) {
          setOrigin(savedLocation);
          setLocationAccuracyM(null);
          setFocusPoint({ lat: savedLocation.lat, lon: savedLocation.lon, zoom: 13, _ts: Date.now() });
          setLocationNotice(
            `Using your saved pin (${savedLocation.lat}, ${savedLocation.lon}); desktop browser reported ${lat}, ${lon} (±${accM} m).`
          );
          setLocatingTarget(null);
          return;
        }

        let label = `My Location (${lat}, ${lon})`;
        try {
          const rev = await api.reverseGeocode(lat, lon);
          if (rev?.label) label = `My Location · ${rev.label}`;
        } catch {
          // keep coordinate label
        }

        const point = { lat, lon, label };
        if (target === "origin") {
          setOrigin(point);
          setLocationAccuracyM(accM);
        } else {
          setDestination(point);
        }

        if (accM > 80) {
          const accText = accM >= 1000 ? `±${(accM / 1000).toFixed(1)} km` : `±${accM} m`;
          setLocationNotice(
            `Browser reported ${lat}, ${lon} (${accText}). Desktop PCs without GPS use ISP/Windows network location. If off, enter exact Lat/Lon or Map Pick and click "Save Pin".`
          );
        } else {
          setLocationNotice(`Hardware GPS locked (${lat}, ${lon}, ±${accM} m).`);
        }

        setFocusPoint({
          lat,
          lon,
          zoom: accM > 3000 ? 11 : 13,
          _ts: Date.now(),
        });
        setLocatingTarget(null);
      };

      watchId = navigator.geolocation.watchPosition(
        (pos) => {
          if (!bestPos || pos.coords.accuracy < bestPos.coords.accuracy) {
            bestPos = pos;
          }
          // Stop early once we have a genuine GPS/Wi-Fi fix (< 150m)
          if (pos.coords.accuracy <= 150) {
            finish(bestPos, null);
          }
        },
        (err) => {
          if (!bestPos) finish(null, err);
        },
        { enableHighAccuracy: true, maximumAge: 0, timeout: 8000 }
      );

      // Give Wi-Fi/GPS up to 3.5s to refine past initial coarse IP estimate
      timerId = setTimeout(() => {
        finish(bestPos, null);
      }, 3500);
    },
    [savedLocation]
  );

  const handleSwap = () => {
    setOrigin(destination);
    setDestination(origin);
  };

  const handlePresetClick = (preset) => {
    setOrigin(preset.origin);
    setDestination(preset.destination);
    runRouteCalculation(preset.origin, preset.destination);
  };

  const handleFocusHotspot = (pt) => {
    setShowAccidentLayer(true);
    setFocusPoint({ ...pt, _ts: Date.now() });
  };

  const cityList = useMemo(() => cities, [cities]);

  const riskDelta = useMemo(() => {
    if (!routeData?.routes?.length) return null;
    const shortest = routeData.routes.find((r) => r.route_type === "shortest");
    const safest = routeData.routes.find((r) => r.route_type === "safest");
    if (!shortest || !safest) return null;
    return Number((shortest.risk_breakdown.final_risk - safest.risk_breakdown.final_risk).toFixed(2));
  }, [routeData]);

  return (
    <div className="relative h-dvh w-screen overflow-hidden">
      {/* Full-Bleed India Map Canvas */}
      <div className="absolute inset-0">
        <IndiaMap
          theme={resolvedTheme}
          origin={origin}
          destination={destination}
          locationAccuracyM={locationAccuracyM}
          clickMode={clickMode}
          onMapSelect={handleMapSelect}
          routes={routeData?.routes || []}
          activeRouteType={activeRouteType}
          showWeatherLayer={showWeatherLayer}
          weatherPoints={weatherPoints}
          showAccidentLayer={showAccidentLayer}
          accidentClusters={accidentClusters}
          focusPoint={focusPoint}
        />
      </div>

      {/* Floating Top Bar */}
      <header className="pointer-events-none fixed top-3 right-3 left-3 z-[700] flex flex-wrap items-center justify-between gap-2">
        <div className="cockpit-glass pointer-events-auto flex items-center gap-3 rounded-2xl px-3.5 py-2">
          <button
            type="button"
            onClick={() => setDockOpen((v) => !v)}
            aria-label={dockOpen ? "Collapse route planner" : "Expand route planner"}
            className="app-muted rounded-lg p-1.5 transition hover:opacity-80"
          >
            {dockOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </button>
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500 to-emerald-500 text-white shadow-sm">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight">SafeRoute AI</span>
                <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                  ALL-INDIA
                </span>
              </div>
              <p className="hidden text-[11px] text-sub sm:block">
                Road Safety &amp; Weather-Aware Mobility Cockpit
              </p>
            </div>
          </div>
        </div>

        {/* Right Telemetry + Overlay Pills + Theme Switcher */}
        <div className="pointer-events-auto flex flex-wrap items-center gap-2">
          {overview && (
            <div className="cockpit-glass hidden items-center gap-3 rounded-2xl px-3.5 py-2 text-[11px] font-medium xl:flex">
              <span>
                <strong>{(overview.road_network.directed_edges / 1e6).toFixed(2)}M</strong> Edges
              </span>
              <span className="text-sub">•</span>
              <span>
                <strong>{overview.weather.grid_points}</strong> Grids
              </span>
              <span className="text-sub">•</span>
              <span>
                <strong>{(overview.accidents.total_validated_accidents / 1000).toFixed(1)}k</strong> Crashes
              </span>
            </div>
          )}

          <div className="cockpit-glass flex items-center gap-1.5 rounded-2xl p-1.5 text-xs">
            <button
              type="button"
              onClick={() => setShowWeatherLayer((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 font-medium transition ${
                showWeatherLayer ? "bg-sky-500 text-white shadow-sm" : "hover:bg-sky-500/10"
              }`}
            >
              <CloudRain className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Weather Grid</span>
            </button>
            <button
              type="button"
              onClick={() => setShowAccidentLayer((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 font-medium transition ${
                showAccidentLayer ? "bg-rose-500 text-white shadow-sm" : "hover:bg-rose-500/10"
              }`}
            >
              <AlertTriangle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Hotspots</span>
            </button>

            {/* Progressive Theme Switcher (System / Light / Dark) */}
            <div ref={themeMenuRef} className="relative">
              <button
                type="button"
                aria-label="Theme settings"
                aria-expanded={themeMenuOpen}
                onClick={() => setThemeMenuOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 font-medium transition hover:bg-sky-500/10"
              >
                {resolvedTheme === "dark" ? (
                  <Moon className="h-3.5 w-3.5 text-sky-400" />
                ) : (
                  <Sun className="h-3.5 w-3.5 text-amber-500" />
                )}
                <span className="hidden md:inline capitalize">{preference}</span>
              </button>

              {themeMenuOpen && (
                <div
                  role="menu"
                  aria-label="Select color theme"
                  className="app-card absolute right-0 mt-2 w-44 rounded-2xl p-1.5 shadow-2xl"
                >
                  {[
                    { id: "system", label: "System Default", icon: Monitor },
                    { id: "light", label: "Daylight Mode", icon: Sun },
                    { id: "dark", label: "Night Cockpit", icon: Moon },
                  ].map(({ id, label, icon: Icon }) => (
                    <button
                      key={id}
                      type="button"
                      role="menuitemradio"
                      aria-checked={preference === id}
                      onClick={() => {
                        setThemePreference(id);
                        setThemeMenuOpen(false);
                      }}
                      className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-medium transition ${
                        preference === id
                          ? "bg-sky-500/15 text-sky-500"
                          : "hover:bg-sky-500/10"
                      }`}
                    >
                      <span className="flex items-center gap-2">
                        <Icon className="h-3.5 w-3.5" />
                        {label}
                      </span>
                      {preference === id && <span className="text-[10px]">●</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Floating Left Route Command Dock */}
      {dockOpen && (
        <aside className="cockpit-glass fixed top-16 bottom-16 left-3 z-[650] flex w-[calc(100vw-1.5rem)] max-w-[390px] flex-col overflow-y-auto rounded-2xl p-3.5 sm:max-h-[calc(100dvh-6.2rem)]">
          {/* Quick Corridor Presets */}
          <div className="mb-3">
            <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-sub">
              <Compass className="h-3 w-3 text-sky-500" />
              Quick India Corridors
            </div>
            <div className="flex flex-wrap gap-1.5">
              {CORRIDOR_PRESETS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => handlePresetClick(p)}
                  className="app-muted rounded-full px-2.5 py-1 text-[11px] font-medium transition hover:bg-sky-500/15 hover:text-sky-500"
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          {/* Origin & Destination with Swap */}
          <div className="space-y-2.5">
            <CityCombobox
              label="Origin"
              dotColor="#0ea5e9"
              value={origin}
              cities={cityList}
              isPickingOnMap={clickMode === "origin"}
              onTogglePickOnMap={() => setClickMode(clickMode === "origin" ? null : "origin")}
              onSelectCity={setOrigin}
              onChangeCoords={(lat, lon) =>
                setOrigin((prev) => ({ ...prev, lat, lon, label: `Coordinates (${lat}° N, ${lon}° E)` }))
              }
              onUseCurrentLocation={() => handleUseCurrentLocation("origin")}
              locatingCurrent={locatingTarget === "origin"}
              onSavePin={handleSaveOriginAsHome}
              hasSavedPin={Boolean(savedLocation)}
              onClearPin={handleClearSavedPin}
            />

            {locationNotice && (
              <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-2.5 py-2 text-[11px] leading-snug text-amber-600 dark:text-amber-300">
                {locationNotice}
              </div>
            )}

            <div className="flex justify-center">
              <button
                type="button"
                onClick={handleSwap}
                aria-label="Swap origin and destination"
                className="app-muted inline-flex items-center gap-1 rounded-full px-3 py-1 text-[11px] font-medium transition hover:opacity-80"
              >
                <ArrowUpDown className="h-3 w-3" />
                Swap
              </button>
            </div>

            <CityCombobox
              label="Destination"
              dotColor="#f43f5e"
              value={destination}
              cities={cityList}
              isPickingOnMap={clickMode === "destination"}
              onTogglePickOnMap={() =>
                setClickMode(clickMode === "destination" ? null : "destination")
              }
              onSelectCity={setDestination}
              onChangeCoords={(lat, lon) =>
                setDestination((prev) => ({ ...prev, lat, lon, label: `Coordinates (${lat}° N, ${lon}° E)` }))
              }
              onUseCurrentLocation={() => handleUseCurrentLocation("destination")}
              locatingCurrent={locatingTarget === "destination"}
            />
          </div>

          {/* Weather Hour & Risk Toggles */}
          <div className="app-muted mt-3 space-y-2 rounded-xl p-3 text-xs">
            <label className="flex items-center justify-between gap-2">
              <span className="font-medium text-sub">Weather Hour</span>
              <select
                value={selectedTimestamp}
                onChange={(e) => setSelectedTimestamp(e.target.value)}
                className="max-w-[185px] rounded-lg border border-hairline bg-transparent px-2 py-1 text-[11px]"
              >
                <option value="latest">Latest Snapshot</option>
                {timestamps.slice(0, 72).map((ts) => (
                  <option key={ts} value={ts}>
                    {ts.replace("T", " ")} IST
                  </option>
                ))}
              </select>
            </label>
            <div className="flex items-center justify-between gap-2 pt-0.5 text-[11px]">
              <label className="flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={useDynamicWeather}
                  onChange={(e) => setUseDynamicWeather(e.target.checked)}
                />
                Weather Risk
              </label>
              <label className="flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={useAccidentRisk}
                  onChange={(e) => setUseAccidentRisk(e.target.checked)}
                />
                Accident History
              </label>
            </div>
          </div>

          <button
            type="button"
            onClick={() => runRouteCalculation(origin, destination)}
            disabled={loadingRoute}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-600 to-emerald-600 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-white shadow-lg transition hover:brightness-110 disabled:opacity-60"
          >
            <Route className="h-4 w-4" />
            {loadingRoute ? "Routing Across India..." : "Compute SafeRoute"}
          </button>

          {routeError && (
            <div
              role="alert"
              className="mt-2.5 rounded-xl border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-500"
            >
              {routeError}
            </div>
          )}

          {/* Compact Route Cards inside Dock */}
          {routeData?.routes?.length > 0 && (
            <div className="mt-3 space-y-2 border-t border-hairline pt-3">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold uppercase tracking-wider text-sub">
                  Recommended Routes
                </span>
                {riskDelta > 0 && (
                  <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                    -{riskDelta} risk on Safest
                  </span>
                )}
              </div>

              {routeData.routes.map((r) => {
                const isSel = r.route_type === activeRouteType;
                return (
                  <button
                    key={r.route_type}
                    type="button"
                    onClick={() => setActiveRouteType(r.route_type)}
                    className={`w-full rounded-xl border p-2.5 text-left transition ${
                      isSel
                        ? "border-sky-500 bg-sky-500/10 shadow-sm"
                        : "border-hairline hover:bg-sky-500/5"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                          ROUTE_BADGE[r.route_type] || ""
                        }`}
                      >
                        {r.route_type}
                      </span>
                      <span className="text-xs font-bold">
                        {r.distance_km} km
                      </span>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-sub">
                      <span>
                        Static {r.risk_breakdown.static_risk} · Weather {r.risk_breakdown.weather_risk}
                      </span>
                      <span className="font-semibold text-amber-500">
                        Risk {r.risk_breakdown.final_risk}/100
                      </span>
                    </div>
                    <div className="mt-0.5 text-[10px] text-sub opacity-85">
                      {ROUTE_HINT[r.route_type]}
                    </div>
                  </button>
                );
              })}

              <button
                type="button"
                onClick={() => {
                  setActiveTab("routes");
                  setDrawerOpen(true);
                }}
                className="w-full rounded-xl border border-hairline py-1.5 text-[11px] font-semibold text-sky-500 transition hover:bg-sky-500/10"
              >
                Open Detailed Risk &amp; Segment Analytics
              </button>
            </div>
          )}
        </aside>
      )}

      {/* Floating Bottom Expandable Intelligence Drawer */}
      <section className="fixed right-3 bottom-3 left-3 z-[680] mx-auto max-w-6xl">
        <div className="cockpit-glass overflow-hidden rounded-2xl">
          {/* Drawer Bar + Accessible Tablist */}
          <div className="flex items-center justify-between gap-2 px-3 py-1.5">
            <div
              role="tablist"
              aria-label="SafeRoute AI Intelligence Tabs"
              className="flex items-center gap-5 overflow-x-auto"
            >
              {[
                { id: "routes", label: "Route Risk DNA", icon: MapPin },
                { id: "weather", label: "Weather Telemetry", icon: CloudRain },
                { id: "accidents", label: "Accident Hotspots", icon: Activity },
              ].map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  id={`tab-${id}`}
                  aria-selected={activeTab === id}
                  onClick={() => {
                    setActiveTab(id);
                    setDrawerOpen(true);
                  }}
                  className="flex items-center gap-1.5 whitespace-nowrap py-2 text-xs font-semibold"
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setDrawerOpen((v) => !v)}
              aria-expanded={drawerOpen}
              className="app-muted inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-semibold transition hover:opacity-85"
            >
              {drawerOpen ? (
                <>
                  Minimize <ChevronDown className="h-3.5 w-3.5" />
                </>
              ) : (
                <>
                  Analytics <ChevronUp className="h-3.5 w-3.5" />
                </>
              )}
            </button>
          </div>

          {drawerOpen && (
            <div className="max-h-[58dvh] overflow-y-auto border-t border-hairline p-4">
              <div role="tabpanel" aria-labelledby="tab-routes" hidden={activeTab !== "routes"}>
                <RouteComparison
                  routeData={routeData}
                  activeRouteType={activeRouteType}
                  onSelectRoute={setActiveRouteType}
                />
              </div>

              <div role="tabpanel" aria-labelledby="tab-weather" hidden={activeTab !== "weather"}>
                <WeatherDashboard
                  originWeather={originWeather}
                  destinationWeather={destWeather}
                  regions={weatherRegions}
                  selectedTimestamp={selectedTimestamp}
                  timestamps={timestamps}
                  onTimestampChange={setSelectedTimestamp}
                  showWeatherLayer={showWeatherLayer}
                  onToggleWeatherLayer={setShowWeatherLayer}
                />
              </div>

              <div role="tabpanel" aria-labelledby="tab-accidents" hidden={activeTab !== "accidents"}>
                <AccidentInsights
                  summary={accidentSummary}
                  hotspots={accidentHotspots}
                  showAccidentLayer={showAccidentLayer}
                  onToggleAccidentLayer={setShowAccidentLayer}
                  onFocusHotspot={handleFocusHotspot}
                />
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
