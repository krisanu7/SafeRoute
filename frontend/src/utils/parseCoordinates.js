/**
 * Parse coordinate strings in common real-world formats:
 * - "22.3661° N, 88.4314° E"
 * - "22.3661 N, 88.4314 E"
 * - "22.3661, 88.4314"
 * - "22.3661 88.4314"
 */
export function parseCoordinateInput(raw) {
  if (!raw || typeof raw !== "string") return null;
  const trimmed = raw.trim();
  const pattern =
    /^(-?\d+(?:\.\d+)?)\s*°?\s*([NSns])?[\s,;]+(-?\d+(?:\.\d+)?)\s*°?\s*([EWew])?$/;
  const match = trimmed.match(pattern);
  if (!match) return null;

  let lat = Number(match[1]);
  const ns = (match[2] || "").toUpperCase();
  let lon = Number(match[3]);
  const ew = (match[4] || "").toUpperCase();

  if (Number.isNaN(lat) || Number.isNaN(lon)) return null;
  if (ns === "S") lat = -Math.abs(lat);
  if (ew === "W") lon = -Math.abs(lon);

  const inIndia = lat >= 6.0 && lat <= 38.0 && lon >= 68.0 && lon <= 98.0;
  return {
    lat: Number(lat.toFixed(5)),
    lon: Number(lon.toFixed(5)),
    inIndia,
  };
}
