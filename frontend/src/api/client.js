const API_BASE = "";

async function requestJson(url, options = {}) {
  const res = await fetch(`${API_BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getOverview: () => requestJson("/api/dashboard/overview"),
  getCities: (q = "") => requestJson(`/api/routes/cities?q=${encodeURIComponent(q)}`),
  searchPlaces: (q) => requestJson(`/api/routes/geocode?q=${encodeURIComponent(q)}`),
  reverseGeocode: (lat, lon) =>
    requestJson(`/api/routes/reverse?lat=${lat}&lon=${lon}`),
  calculateRoutes: (payload) =>
    requestJson("/api/routes/calculate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getWeatherTimestamps: (limit = 168) =>
    requestJson(`/api/weather/timestamps?limit=${limit}`),
  getWeatherGrid: (timestamp = "latest") =>
    requestJson(`/api/weather/grid?timestamp=${encodeURIComponent(timestamp)}`),
  getWeatherRegions: () => requestJson("/api/weather/regions"),
  getPointWeather: (lat, lon, timestamp = "latest") =>
    requestJson(
      `/api/weather/point?lat=${lat}&lon=${lon}&timestamp=${encodeURIComponent(timestamp)}`
    ),
  getAccidentSummary: () => requestJson("/api/accidents/summary"),
  getAccidentClusters: () => requestJson("/api/accidents/clusters"),
  getAccidentHotspots: (limit = 50) =>
    requestJson(`/api/accidents/hotspots?limit=${limit}`),
};
