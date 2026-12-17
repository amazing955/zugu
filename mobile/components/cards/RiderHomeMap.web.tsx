import { useEffect, useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import { MapContainer, Marker, Polyline, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { AppIcon } from "../common/Icon";
import { colors, radii, typography } from "../../theme/tokens";

type Coordinates = { latitude: number; longitude: number };

interface Props {
  target?: Coordinates | null;
  targetLabel?: string;
}

const DEFAULT_CENTER: [number, number] = [0.3476, 32.5825];
const riderIcon = L.divIcon({
  className: "zugu-rider-marker",
  html: '<div style="width:48px;height:48px;display:flex;align-items:center;justify-content:center;border-radius:50%;background:#078447;border:3px solid #fff;box-shadow:0 3px 12px #0005;font-size:27px;line-height:1" aria-label="Boda rider">🏍️</div>',
  iconSize: [48, 48],
  iconAnchor: [24, 24],
});
const targetIcon = L.divIcon({
  className: "zugu-passenger-marker",
  html: '<div style="width:44px;height:44px;display:flex;align-items:center;justify-content:center;border-radius:50%;background:#fff;border:3px solid #078447;box-shadow:0 3px 12px #0005;font-size:23px;line-height:1" aria-label="Passenger pickup">👤</div>',
  iconSize: [44, 44],
  iconAnchor: [22, 22],
});

function FitRiderMap({ position, target }: { position: Coordinates | null; target: Coordinates | null }) {
  const map = useMap();
  useEffect(() => {
    if (position && target) {
      map.fitBounds([[position.latitude, position.longitude], [target.latitude, target.longitude]], { padding: [55, 55] });
    } else if (position) {
      map.flyTo([position.latitude, position.longitude], 15);
    }
  }, [map, position?.latitude, position?.longitude, target?.latitude, target?.longitude]);
  return null;
}

export function RiderHomeMap({ target = null, targetLabel }: Props) {
  const [position, setPosition] = useState<Coordinates | null>(null);
  const [permissionMessage, setPermissionMessage] = useState("Finding your current location...");
  const [route, setRoute] = useState<[number, number][]>([]);
  const [openingNavigation, setOpeningNavigation] = useState(false);

  const supportsGeolocation = typeof navigator !== "undefined" && Boolean(navigator.geolocation);

  useEffect(() => {
    if (!supportsGeolocation) return;
    const watchId = navigator.geolocation.watchPosition(
      (result) => {
        setPosition({ latitude: result.coords.latitude, longitude: result.coords.longitude });
        setPermissionMessage("Your current location");
      },
      () => setPermissionMessage("Allow location access to show your position on the map."),
      { enableHighAccuracy: true, maximumAge: 10000, timeout: 15000 },
    );
    return () => navigator.geolocation.clearWatch(watchId);
  }, [supportsGeolocation]);

  useEffect(() => {
    if (!position || !target) return;
    let cancelled = false;
    const url = `https://router.project-osrm.org/route/v1/driving/${position.longitude},${position.latitude};${target.longitude},${target.latitude}?overview=full&geometries=geojson`;
    void fetch(url)
      .then((response) => {
        if (!response.ok) throw new Error("Route unavailable");
        return response.json();
      })
      .then((payload: { routes?: { geometry?: { coordinates?: [number, number][] } }[] }) => {
        const coordinates = payload.routes?.[0]?.geometry?.coordinates;
        if (!cancelled && coordinates?.length) setRoute(coordinates.map(([longitude, latitude]) => [latitude, longitude]));
      })
      .catch(() => {
        if (!cancelled) setRoute([]);
      });
    return () => { cancelled = true; };
  }, [position?.latitude, position?.longitude, target?.latitude, target?.longitude]);

  async function openNavigation() {
    if (!target) return;
    setOpeningNavigation(true);
    try {
      const destination = `${target.latitude},${target.longitude}`;
      const origin = position ? `&origin=${position.latitude},${position.longitude}` : "";
      await Linking.openURL(`https://www.google.com/maps/dir/?api=1&destination=${destination}${origin}&travelmode=driving&dir_action=navigate`).catch(() => undefined);
    } finally {
      setOpeningNavigation(false);
    }
  }

  const center = position ? [position.latitude, position.longitude] as [number, number] : DEFAULT_CENTER;

  return (
    <View style={{ height: 270, borderRadius: 24, overflow: "hidden", backgroundColor: "#E5ECE8", borderWidth: 1, borderColor: colors.border }}>
      <MapContainer center={center} zoom={14} scrollWheelZoom zoomControl style={{ width: "100%", height: "100%" }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19} />
        <FitRiderMap position={position} target={target} />
        {position ? <Marker position={[position.latitude, position.longitude]} icon={riderIcon} /> : null}
        {target ? <Marker position={[target.latitude, target.longitude]} icon={targetIcon} /> : null}
        {position && target && route.length > 1 ? <Polyline positions={route} pathOptions={{ color: colors.green, weight: 5 }} /> : null}
      </MapContainer>
      <View style={{ position: "absolute", top: 12, left: 12, right: 12, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 12, paddingVertical: 10, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.96)" }}>
        <View style={{ width: 9, height: 9, borderRadius: 5, backgroundColor: position ? colors.green : "#D97706" }} />
        <View style={{ flex: 1 }}>
          <Text style={{ color: colors.text, fontFamily: typography.family.bold, fontSize: 11 }}>{target ? "Route to your next stop" : "Your rider map"}</Text>
          <Text numberOfLines={1} style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>{target ? targetLabel : supportsGeolocation ? permissionMessage : "Location is not supported by this browser."}</Text>
        </View>
      </View>
      {target ? (
        <Pressable
          accessibilityRole="button"
          onPress={() => void openNavigation()}
          disabled={openingNavigation}
          style={{ position: "absolute", left: 12, right: 12, bottom: 12, minHeight: 46, borderRadius: radii.pill, backgroundColor: "#078447", flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 9, opacity: openingNavigation ? 0.75 : 1, elevation: 4 }}
        >
          <AppIcon name="pin" color={colors.white} size={17} />
          <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 12 }}>{openingNavigation ? "Opening navigation..." : "Start navigation"}</Text>
        </Pressable>
      ) : null}
      <View style={{ position: "absolute", bottom: 8, right: 8, backgroundColor: "rgba(255,255,255,0.94)", borderRadius: 6, paddingHorizontal: 7, paddingVertical: 4 }}>
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 8 }}>© OpenStreetMap</Text>
      </View>
    </View>
  );
}
