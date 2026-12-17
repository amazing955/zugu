import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";
import { MapContainer, Marker, Polyline, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { API_BASE_URL } from "../../services/api/client";
import { readAccessToken } from "../../services/secureTokens";
import { colors, radii, typography } from "../../theme/tokens";
import type { Trip } from "../../services/api/trips";

type Coordinates = { latitude: number; longitude: number };
type TrackingMode = "share" | "follow";

function websocketUrl(tripId: string, token: string) {
  const apiUrl = new URL(API_BASE_URL);
  const protocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
  return protocol + "//" + apiUrl.host + "/ws/trips/" + encodeURIComponent(tripId) + "/tracking/?token=" + encodeURIComponent(token);
}

const riderIcon = L.divIcon({
  className: "zugu-map-marker",
  html: '<div style="width:48px;height:48px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#078447;border:3px solid white;box-shadow:0 3px 10px #0005;font-size:25px">🏍️</div>',
  iconSize: [48, 48],
  iconAnchor: [24, 24],
});
const passengerIcon = L.divIcon({
  className: "zugu-map-marker",
  html: '<div style="width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:white;border:3px solid #078447;box-shadow:0 3px 10px #0005;font-size:22px">👤</div>',
  iconSize: [44, 44],
  iconAnchor: [22, 22],
});
const destinationIcon = L.divIcon({
  className: "zugu-map-marker",
  html: '<div style="width:18px;height:18px;border-radius:50%;background:#E6A23C;border:4px solid white;box-shadow:0 2px 8px #0005"></div>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

function FitTripBounds({ points }: { points: Coordinates[] }) {
  const map = useMap();
  const signature = points.map((point) => point.latitude + "," + point.longitude).join("|");
  useEffect(() => {
    if (points.length > 1) {
      map.fitBounds(points.map((point) => [point.latitude, point.longitude]), { padding: [35, 35], maxZoom: 16 });
    } else if (points.length === 1) {
      map.setView([points[0].latitude, points[0].longitude], 15);
    }
  }, [map, signature]);
  return null;
}

export function TripLiveMap({ trip, mode }: { trip: Trip; mode: TrackingMode }) {
  const [riderPosition, setRiderPosition] = useState<Coordinates | null>(null);
  const [passengerPosition, setPassengerPosition] = useState<Coordinates | null>(null);
  const [connection, setConnection] = useState("Connecting to live tracking...");
  const pickup = useMemo(() => ({
    latitude: Number(trip.pickup_latitude),
    longitude: Number(trip.pickup_longitude),
  }), [trip.pickup_latitude, trip.pickup_longitude]);
  const destination = useMemo(() => ({
    latitude: Number(trip.destination_latitude),
    longitude: Number(trip.destination_longitude),
  }), [trip.destination_latitude, trip.destination_longitude]);
  const points = useMemo(() => [
    pickup,
    destination,
    ...(riderPosition ? [riderPosition] : []),
    ...(passengerPosition ? [passengerPosition] : []),
  ], [pickup, destination, riderPosition, passengerPosition]);

  useEffect(() => {
    let mounted = true;
    let watchId: number | null = null;
    let socket: WebSocket | null = null;
    let latestPosition: Coordinates | null = null;

    async function startTracking() {
      try {
        const token = await readAccessToken();
        if (!mounted) return;
        if (!token) {
          setConnection("Sign in again to use live tracking.");
          return;
        }
        socket = new WebSocket(websocketUrl(trip.trip_id, token));
        socket.onopen = () => {
          if (!mounted) return;
          setConnection("Live trip tracking connected");
          if (latestPosition && socket?.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "location_update", ...latestPosition }));
          }
        };
        socket.onmessage = (event) => {
          try {
            const message = JSON.parse(String(event.data));
            if (message.type === "rider_location" || message.type === "passenger_location") {
              const point = { latitude: Number(message.latitude), longitude: Number(message.longitude) };
              if (!Number.isFinite(point.latitude) || !Number.isFinite(point.longitude)) return;
              if (message.type === "rider_location") setRiderPosition(point);
              else setPassengerPosition(point);
              setConnection(message.type === "rider_location" ? "Rider location is live" : "Passenger location is live");
            } else if (message.type === "error") {
              setConnection(message.message || "Live tracking update failed");
            }
          } catch {
            setConnection("Received an unreadable tracking update.");
          }
        };
        socket.onerror = () => { if (mounted) setConnection("Live tracking connection unavailable."); };
        socket.onclose = () => { if (mounted) setConnection("Live tracking disconnected."); };

        if (!navigator.geolocation) {
          setConnection("This browser does not support location sharing.");
          return;
        }
        watchId = navigator.geolocation.watchPosition(
          (position) => {
            const point = { latitude: position.coords.latitude, longitude: position.coords.longitude };
            latestPosition = point;
            if (mode === "share") setRiderPosition(point);
            else setPassengerPosition(point);
            if (socket?.readyState === WebSocket.OPEN) {
              socket.send(JSON.stringify({
                type: "location_update",
                ...point,
                accuracy: position.coords.accuracy,
                speed: position.coords.speed,
                timestamp: new Date(position.timestamp).toISOString(),
              }));
            }
          },
          (error) => { if (mounted) setConnection(error.message || "Allow location access to share your location."); },
          { enableHighAccuracy: true, maximumAge: 3000, timeout: 15000 },
        );
      } catch (error) {
        if (mounted) setConnection(error instanceof Error ? error.message : "Could not start live tracking.");
      }
    }
    void startTracking();
    return () => {
      mounted = false;
      if (watchId !== null && navigator.geolocation) navigator.geolocation.clearWatch(watchId);
      if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
    };
  }, [trip.trip_id, mode]);

  const routeStart = riderPosition ?? pickup;
  const routeEnd = trip.status === "IN_PROGRESS" ? destination : pickup;

  return (
    <View style={{ height: 250, overflow: "hidden", borderRadius: radii.lg, backgroundColor: "#DCE7E8" }}>
      <MapContainer center={[pickup.latitude, pickup.longitude]} zoom={14} zoomControl style={{ width: "100%", height: "100%" }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={19}
        />
        <FitTripBounds points={points} />
        {!passengerPosition ? <Marker position={[pickup.latitude, pickup.longitude]} icon={passengerIcon} /> : null}
        {passengerPosition ? <Marker position={[passengerPosition.latitude, passengerPosition.longitude]} icon={passengerIcon} /> : null}
        {riderPosition ? <Marker position={[riderPosition.latitude, riderPosition.longitude]} icon={riderIcon} /> : null}
        <Marker position={[destination.latitude, destination.longitude]} icon={destinationIcon} />
        <Polyline
          positions={[[routeStart.latitude, routeStart.longitude], [routeEnd.latitude, routeEnd.longitude]]}
          pathOptions={{ color: colors.green, weight: 4, opacity: 0.8, dashArray: "8 8" }}
        />
      </MapContainer>
      <View style={{ position: "absolute", top: 10, left: 10, right: 10, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 12, paddingVertical: 8, borderRadius: radii.md, backgroundColor: "rgba(255,255,255,0.96)" }}>
        {connection.includes("live") || connection.includes("connected") ? <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: colors.green }} /> : <ActivityIndicator size="small" color={colors.blue} />}
        <Text numberOfLines={2} style={{ flex: 1, color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 11 }}>{connection}</Text>
      </View>
      <View style={{ position: "absolute", bottom: 7, right: 8, borderRadius: 5, backgroundColor: "rgba(255,255,255,0.95)", paddingHorizontal: 7, paddingVertical: 4 }}>
        <Text style={{ color: colors.darkBlue, fontSize: 9 }}>© OpenStreetMap contributors</Text>
      </View>
    </View>
  );
}
