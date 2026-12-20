import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Crosshair, Loader2, LocateFixed, MapPin, Navigation, Search } from "lucide-react";
import { api } from "../api/client";
import { parseCoordinateInput } from "../utils/parseCoordinates";

export default function CityCombobox({
  label,
  dotColor,
  value,
  cities,
  isPickingOnMap,
  onTogglePickOnMap,
  onSelectCity,
  onChangeCoords,
  onUseCurrentLocation,
  locatingCurrent,
  onSavePin,
  hasSavedPin,
  onClearPin,
}) {
  const inputId = useId();
  const [query, setQuery] = useState(value?.label || "");
  const [open, setOpen] = useState(false);
  const [showCoords, setShowCoords] = useState(false);
  const [remoteResults, setRemoteResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const wrapperRef = useRef(null);

  useEffect(() => {
    setQuery(value?.label || `${value?.lat ?? ""}, ${value?.lon ?? ""}`);
  }, [value?.label, value?.lat, value?.lon]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const parsedCoord = useMemo(() => parseCoordinateInput(query), [query]);

  // Debounced live India landmark/station search via /api/routes/geocode
  useEffect(() => {
    const q = query.trim();
    const isSameLabel = q.toLowerCase() === (value?.label || "").toLowerCase();
    if (!open || q.length < 2 || isSameLabel || parsedCoord) {
      setRemoteResults([]);
      setSearching(false);
      return;
    }

    let cancelled = false;
    setSearching(true);
    const timer = setTimeout(async () => {
      try {
        const res = await api.searchPlaces(q);
        if (!cancelled) {
          setRemoteResults(res.results || []);
        }
      } catch {
        if (!cancelled) setRemoteResults([]);
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 320);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, open, value?.label, parsedCoord]);

  const localFiltered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q || q === (value?.label || "").toLowerCase()) {
      return cities.slice(0, 8).map((c) => ({
        ...c,
        label: `${c.name}, ${c.state}`,
        kind: "city",
      }));
    }
    return cities
      .filter(
        (c) =>
          c.name.toLowerCase().includes(q) ||
          c.state.toLowerCase().includes(q)
      )
      .slice(0, 6)
      .map((c) => ({
        ...c,
        label: `${c.name}, ${c.state}`,
        kind: "city",
      }));
  }, [cities, query, value?.label]);

  const displayItems = useMemo(() => {
    if (remoteResults.length > 0) return remoteResults;
    return localFiltered;
  }, [remoteResults, localFiltered]);

  const applyParsedCoord = () => {
    if (!parsedCoord || !parsedCoord.inIndia) return;
    onSelectCity({
      lat: parsedCoord.lat,
      lon: parsedCoord.lon,
      label: `Coordinates (${parsedCoord.lat}° N, ${parsedCoord.lon}° E)`,
    });
    setOpen(false);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") {
      if (parsedCoord && parsedCoord.inIndia) {
        e.preventDefault();
        applyParsedCoord();
      } else if (displayItems.length > 0 && open) {
        e.preventDefault();
        const first = displayItems[0];
        onSelectCity({ ...first, label: first.label || `${first.name}, ${first.state}` });
        setOpen(false);
      }
    }
  };

  return (
    <div ref={wrapperRef} className="relative space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <label
          htmlFor={inputId}
          className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-sub"
        >
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: dotColor }}
          />
          {label}
        </label>
        <div className="flex items-center gap-1">
          {onUseCurrentLocation && (
            <button
              type="button"
              onClick={onUseCurrentLocation}
              disabled={locatingCurrent}
              title="Use your live GPS location"
              className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-500 transition hover:bg-emerald-500/25 disabled:opacity-60"
            >
              {locatingCurrent ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <LocateFixed className="h-3 w-3" />
              )}
              {locatingCurrent ? "Locating" : "Current"}
            </button>
          )}
          {onSavePin && (
            <button
              type="button"
              onClick={onSavePin}
              title="Save this exact spot as your Current Location pin"
              className="app-muted rounded-md px-1.5 py-0.5 text-[10px] font-medium text-sub hover:opacity-80"
            >
              Save Pin
            </button>
          )}
          {hasSavedPin && onClearPin && (
            <button
              type="button"
              onClick={onClearPin}
              title="Clear saved Current Location pin"
              className="rounded-md bg-rose-500/10 px-1.5 py-0.5 text-[10px] font-medium text-rose-500 hover:bg-rose-500/20"
            >
              Clear Pin
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowCoords((v) => !v)}
            className={`rounded-md px-1.5 py-0.5 text-[10px] font-medium transition ${
              showCoords ? "bg-sky-500/15 text-sky-500" : "app-muted text-sub hover:opacity-80"
            }`}
          >
            {showCoords ? "Hide Lat/Lon" : "Lat/Lon"}
          </button>
          <button
            type="button"
            onClick={onTogglePickOnMap}
            className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-medium transition ${
              isPickingOnMap
                ? "bg-sky-500 text-white shadow-sm"
                : "app-muted hover:opacity-85"
            }`}
          >
            <Crosshair className="h-3 w-3" />
            {isPickingOnMap ? "Click Map" : "Map"}
          </button>
        </div>
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-sub" />
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          value={query}
          placeholder="Search station, metro, city or paste 22.3661° N, 88.4314° E"
          onFocus={() => setOpen(true)}
          onKeyDown={handleKeyDown}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          className="w-full rounded-xl border border-hairline bg-transparent py-2 pr-8 pl-8 text-xs font-medium outline-none transition focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20"
        />
        {searching && (
          <Loader2 className="pointer-events-none absolute top-1/2 right-2.5 h-3.5 w-3.5 -translate-y-1/2 animate-spin text-sky-500" />
        )}
      </div>

      {open && (parsedCoord || displayItems.length > 0 || searching) && (
        <ul
          role="listbox"
          className="app-card absolute right-0 left-0 z-50 max-h-60 overflow-y-auto rounded-xl p-1 shadow-xl"
        >
          {parsedCoord && (
            <li>
              {parsedCoord.inIndia ? (
                <button
                  type="button"
                  onClick={applyParsedCoord}
                  className="flex w-full items-center justify-between rounded-lg bg-sky-500/10 px-2.5 py-2 text-left text-xs font-semibold text-sky-500 hover:bg-sky-500/20"
                >
                  <span className="flex items-center gap-2">
                    <Navigation className="h-3.5 w-3.5" />
                    Use Coordinates: {parsedCoord.lat}° N, {parsedCoord.lon}° E
                  </span>
                  <span className="text-[10px]">Enter</span>
                </button>
              ) : (
                <div className="px-2.5 py-2 text-xs text-rose-500">
                  Coordinates ({parsedCoord.lat}, {parsedCoord.lon}) are outside India (6°–38°N, 68°–98°E).
                </div>
              )}
            </li>
          )}

          {!parsedCoord &&
            displayItems.map((c, idx) => (
              <li key={`${c.label}-${c.lat}-${idx}`}>
                <button
                  type="button"
                  onClick={() => {
                    onSelectCity({
                      ...c,
                      label: c.label || `${c.name}, ${c.state}`,
                    });
                    setOpen(false);
                  }}
                  className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition hover:bg-sky-500/10"
                >
                  <span className="flex min-w-0 items-center gap-2 font-medium">
                    <MapPin className="h-3.5 w-3.5 shrink-0 text-sky-500" />
                    <span className="truncate">{c.label || c.name}</span>
                  </span>
                  <span className="app-muted shrink-0 rounded px-1.5 py-0.5 text-[10px] text-sub capitalize">
                    {c.kind || "place"}
                  </span>
                </button>
              </li>
            ))}

          {!parsedCoord && !searching && displayItems.length === 0 && (
            <li className="px-2.5 py-2 text-xs text-sub">
              No matching Indian place found. Try pasting coordinates like{" "}
              <code>22.3661, 88.4314</code>.
            </li>
          )}
        </ul>
      )}

      {showCoords && (
        <div className="grid grid-cols-2 gap-2 pt-0.5">
          <label className="space-y-0.5 text-[10px] text-sub">
            <span>Latitude (°N)</span>
            <input
              type="number"
              step="0.0001"
              min="6"
              max="38"
              aria-label={`${label} latitude`}
              value={value.lat}
              onChange={(e) => onChangeCoords(Number(e.target.value), value.lon)}
              className="w-full rounded-lg border border-hairline bg-transparent px-2.5 py-1 text-[11px] font-mono text-current outline-none focus:border-sky-500"
            />
          </label>
          <label className="space-y-0.5 text-[10px] text-sub">
            <span>Longitude (°E)</span>
            <input
              type="number"
              step="0.0001"
              min="68"
              max="98"
              aria-label={`${label} longitude`}
              value={value.lon}
              onChange={(e) => onChangeCoords(value.lat, Number(e.target.value))}
              className="w-full rounded-lg border border-hairline bg-transparent px-2.5 py-1 text-[11px] font-mono text-current outline-none focus:border-sky-500"
            />
          </label>
        </div>
      )}
    </div>
  );
}
