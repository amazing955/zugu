export interface PlaceResult {
  label: string;
  latitude: number;
  longitude: number;
}

interface PhotonFeature {
  geometry?: { coordinates?: [number, number] };
  properties?: Record<string, string | undefined>;
}

function toPlace(feature: PhotonFeature, fallback = "Selected location"): PlaceResult | null {
  const coordinates = feature.geometry?.coordinates;
  if (!coordinates || coordinates.length < 2) return null;
  const properties = feature.properties ?? {};
  const label = [
    properties.name,
    properties.housenumber && properties.street
      ? `${properties.housenumber} ${properties.street}`
      : properties.street,
    properties.suburb,
    properties.district,
    properties.city || properties.town || properties.village,
    properties.state,
    properties.country,
  ].filter(Boolean).join(", ") || fallback;
  return { label, longitude: coordinates[0], latitude: coordinates[1] };
}

/** Search Photon (OpenStreetMap data) and return several address suggestions. */
export async function searchOpenStreetMapPlaces(query: string): Promise<PlaceResult[]> {
  const trimmed = query.trim();
  if (trimmed.length < 3) return [];
  const params = new URLSearchParams({
    q: trimmed,
    limit: "6",
    lat: "0.3476",
    lon: "32.5825",
    lang: "en",
  });
  const response = await fetch(`https://photon.komoot.io/api/?${params.toString()}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error("The place search service is temporarily unavailable.");
  const payload = await response.json() as { features?: PhotonFeature[] };
  const seen = new Set<string>();
  return (payload.features ?? [])
    .map((feature) => toPlace(feature, trimmed))
    .filter((place): place is PlaceResult => place !== null)
    .filter((place) => {
      // Photon can occasionally return the same feature more than once.
      // Remove exact duplicates while keeping same-named places at different
      // coordinates as separate, selectable results.
      const key = `${place.latitude.toFixed(6)}:${place.longitude.toFixed(6)}:${place.label.trim().toLocaleLowerCase()}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

/** Keep the single-result helper for existing booking flows. */
export async function searchOpenStreetMapPlace(query: string): Promise<PlaceResult | null> {
  return (await searchOpenStreetMapPlaces(query))[0] ?? null;
}

export async function reverseGeocodeOpenStreetMapPlace(
  latitude: number,
  longitude: number,
): Promise<PlaceResult | null> {
  const params = new URLSearchParams({
    lat: String(latitude),
    lon: String(longitude),
    lang: "en",
  });
  const response = await fetch(`https://photon.komoot.io/reverse?${params.toString()}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error("Could not resolve your current address.");
  const payload = await response.json() as { features?: PhotonFeature[] };
  return payload.features?.[0] ? toPlace(payload.features[0], "Current location") : null;
}
