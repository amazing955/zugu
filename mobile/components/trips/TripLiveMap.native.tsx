import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";
import MapView, { Marker, Polyline, UrlTile, type Region } from "react-native-maps";
import * as Location from "expo-location";
import { API_BASE_URL } from "../../services/api/client";
import { readAccessToken } from "../../services/secureTokens";
import { colors, radii, typography } from "../../theme/tokens";
import type { Trip } from "../../services/api/trips";

type Coordinates = { latitude: number; longitude: number };
type TrackingMode = "share" | "follow";

function websocketUrl(tripId: string, token: string) {
  const apiUrl = new URL(API_BASE_URL);
  const protocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
  const host = apiUrl.host;
  return `${protocol}//${host}/ws/trips/${encodeURIComponent(tripId)}/tracking/?token=${encodeURIComponent(token)}`;
}

export function TripLiveMap({ trip, mode }: { trip: Trip; mode: TrackingMode }) {
  const map = useRef<MapView>(null);
  const socket = useRef<WebSocket | null>(null);
  const latestPosition = useRef<Coordinates | null>(null);
  const [riderPosition, setRiderPosition] = useState<Coordinates | null>(null);
  const [passengerPosition, setPassengerPosition] = useState<Coordinates | null>(null);
  const [routeCoordinates, setRouteCoordinates] = useState<Coordinates[]>([]);
  const [connection, setConnection] = useState("Connecting to live tracking...");

  const pickup = {
    latitude: Number(trip.pickup_latitude),
    longitude: Number(trip.pickup_longitude),
  };
  const destination = {
    latitude: Number(trip.destination_latitude),
    longitude: Number(trip.destination_longitude),
  };
  const target = trip.status === "IN_PROGRESS" ? destination : pickup;
  const initial = riderPosition ?? pickup;
  const region: Region = {
    ...initial,
    latitudeDelta: 0.035,
    longitudeDelta: 0.035,
  };

  useEffect(() => {
    let active = true;
    const routeStart = riderPosition ?? pickup;
    const routeEnd = trip.status === "IN_PROGRESS" ? destination : pickup;
    const routeUrl = `https://router.project-osrm.org/route/v1/driving/${routeStart.longitude},${routeStart.latitude};${routeEnd.longitude},${routeEnd.latitude}?overview=full&geometries=geojson`;
    void fetch(routeUrl)
      .then((response) => {
        if (!response.ok) throw new Error("Route service unavailable");
        return response.json();
      })
      .then((payload: {
        routes?: { geometry?: { coordinates?: [number, number][] } }[];
      }) => {
        const coordinates = payload.routes?.[0]?.geometry?.coordinates;
        if (active && coordinates?.length) {
          setRouteCoordinates(coordinates.map(([longitude, latitude]) => ({ latitude, longitude })));
        }
      })
      .catch(() => {
        if (active) setRouteCoordinates([]);
      });
    return () => { active = false; };
  }, [
    pickup.latitude, pickup.longitude, destination.latitude, destination.longitude,
    riderPosition?.latitude, riderPosition?.longitude, trip.status,
  ]);

  useEffect(() => {
    let mounted = true;
    let locationSubscription: Location.LocationSubscription | null = null;
    let activeSocket: WebSocket | null = null;

    async function startTracking() {
      try {
        const token = await readAccessToken();
        if (!mounted) return;
        if (!token) {
          setConnection("Sign in again to use live tracking.");
          return;
        }

        activeSocket = new WebSocket(websocketUrl(trip.trip_id, token));
        socket.current = activeSocket;

        activeSocket.onopen = () => {
          if (!mounted) return;
          setConnection("Live trip tracking connected");
          if (latestPosition.current) {
            activeSocket?.send(JSON.stringify({
              type: "location_update",
              ...latestPosition.current,
            }));
          }
        };

        activeSocket.onmessage = (event) => {
          try {
            const message = JSON.parse(String(event.data));
            if (message.type === "rider_location" || message.type === "passenger_location") {
              const point = {
                latitude: Number(message.latitude),
                longitude: Number(message.longitude),
              };
              if (Number.isFinite(point.latitude) && Number.isFinite(point.longitude)) {
                if (message.type === "rider_location") setRiderPosition(point);
                else setPassengerPosition(point);
                setConnection(message.type === "rider_location"
                  ? "Rider location is live"
                  : "Passenger location is live");
              }
            } else if (message.type === "error") {
              setConnection(message.message || "Live tracking update failed");
            }
          } catch {
            setConnection("Received an unreadable tracking update.");
          }
        };

        activeSocket.onerror = () => {
          if (mounted) setConnection("Live tracking connection unavailable.");
        };
        activeSocket.onclose = (event) => {
          if (!mounted) return;
          setConnection(event.code === 4403 || event.code === 4401
            ? "You are not authorised to track this ride."
            : "Live tracking disconnected.");
        };

        {
          const permission = await Location.requestForegroundPermissionsAsync();
          if (!mounted) return;
          if (permission.status !== "granted") {
            setConnection("Allow location access to share your ride location.");
            return;
          }

          const current = await Location.getCurrentPositionAsync({
            accuracy: Location.Accuracy.High,
          });
          const firstPoint = {
            latitude: current.coords.latitude,
            longitude: current.coords.longitude,
          };
          latestPosition.current = firstPoint;
          if (mode === "share") setRiderPosition(firstPoint);
          else setPassengerPosition(firstPoint);
          if (activeSocket.readyState === WebSocket.OPEN) {
            activeSocket.send(JSON.stringify({
              type: "location_update",
              ...firstPoint,
              accuracy: current.coords.accuracy,
              speed: current.coords.speed,
              timestamp: new Date(current.timestamp).toISOString(),
            }));
          }

          locationSubscription = await Location.watchPositionAsync(
            {
              accuracy: Location.Accuracy.High,
              timeInterval: 4000,
              distanceInterval: 5,
            },
            (position) => {
              const point = {
                latitude: position.coords.latitude,
                longitude: position.coords.longitude,
              };
              latestPosition.current = point;
              if (mode === "share") setRiderPosition(point);
              else setPassengerPosition(point);
              if (activeSocket?.readyState === WebSocket.OPEN) {
                activeSocket.send(JSON.stringify({
                  type: "location_update",
                  ...point,
                  accuracy: position.coords.accuracy,
                  speed: position.coords.speed,
                  timestamp: new Date(position.timestamp).toISOString(),
                }));
              }
            },
          );
        }
      } catch (error) {
        if (mounted) setConnection(error instanceof Error ? error.message : "Could not start live tracking.");
      }
    }

    void startTracking();

    return () => {
      mounted = false;
      locationSubscription?.remove();
      if (activeSocket && activeSocket.readyState < WebSocket.CLOSING) activeSocket.close();
      if (socket.current === activeSocket) socket.current = null;
    };
  }, [trip.trip_id, mode]);

  useEffect(() => {
    const points = [
      pickup,
      destination,
      ...(riderPosition ? [riderPosition] : []),
      ...(passengerPosition ? [passengerPosition] : []),
    ];
    if (points.length > 1) {
      map.current?.fitToCoordinates(points, {
        edgePadding: { top: 65, right: 45, bottom: 65, left: 45 },
        animated: true,
      });
    } else {
      map.current?.animateToRegion(region, 350);
    }
  }, [
    riderPosition?.latitude,
    riderPosition?.longitude,
    passengerPosition?.latitude,
    passengerPosition?.longitude,
    trip.trip_id,
    trip.status,
    pickup.latitude,
    pickup.longitude,
    destination.latitude,
    destination.longitude,
  ]);

  return (
    <View className="overflow-hidden" style={{ height: 250, borderRadius: radii.lg, backgroundColor: "#DCE7E8" }}>
      <MapView
        ref={map}
        mapType="none"
        style={{ flex: 1 }}
        initialRegion={region}
        showsUserLocation={false}
        showsMyLocationButton={false}
        showsCompass
        toolbarEnabled={false}
      >
        <UrlTile
          urlTemplate="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maximumZ={19}
          tileSize={256}
          shouldReplaceMapContent
        />
        {!passengerPosition ? <Marker coordinate={pickup} title="Passenger pickup" anchor={{ x: 0.5, y: 0.5 }}>
          <View
            className="items-center justify-center"
            style={{
              width: 44,
              height: 44,
              borderRadius: 22,
              borderWidth: 3,
              borderColor: "#078447",
              backgroundColor: "#FFFFFF",
              elevation: 6,
              shadowColor: "#000000",
              shadowOpacity: 0.2,
              shadowRadius: 5,
            }}
          >
            <Text style={{ fontSize: 22 }}>👤</Text>
          </View>
        </Marker> : null}
        {passengerPosition ? (
          <Marker coordinate={passengerPosition} title="Passenger live location" anchor={{ x: 0.5, y: 0.5 }}>
            <View
              className="items-center justify-center"
              style={{
                width: 44,
                height: 44,
                borderRadius: 22,
                borderWidth: 3,
                borderColor: "#078447",
                backgroundColor: "#FFFFFF",
                elevation: 6,
                shadowColor: "#000000",
                shadowOpacity: 0.2,
                shadowRadius: 5,
              }}
            >
              <Text style={{ fontSize: 22 }}>👤</Text>
            </View>
          </Marker>
        ) : null}
        <Marker coordinate={destination} title="Destination" pinColor={colors.orange} />
        {riderPosition ? (
          <Marker coordinate={riderPosition} title="ZUGU boda rider" anchor={{ x: 0.5, y: 0.5 }}>
            <View
              className="items-center justify-center"
              style={{
                width: 48,
                height: 48,
                borderRadius: 24,
                borderWidth: 3,
                borderColor: "#FFFFFF",
                backgroundColor: "#078447",
                elevation: 7,
                shadowColor: "#000000",
                shadowOpacity: 0.24,
                shadowRadius: 6,
              }}
            >
              <Text style={{ fontSize: 25 }}>🏍️</Text>
            </View>
          </Marker>
        ) : null}
        <Polyline
          coordinates={routeCoordinates.length > 1 ? routeCoordinates : [riderPosition ?? pickup, target]}
          strokeColor={colors.green}
          strokeWidth={5}
        />
      </MapView>

      <View
        className="absolute left-3 right-3 top-3 flex-row items-center gap-2 px-3 py-2"
        style={{ borderRadius: radii.md, backgroundColor: "rgba(255,255,255,0.96)" }}
      >
        {connection.includes("live") || connection.includes("Sharing") || connection.includes("connected") ? (
          <View className="h-2 w-2 rounded-full" style={{ backgroundColor: colors.green }} />
        ) : (
          <ActivityIndicator size="small" color={colors.blue} />
        )}
        <Text numberOfLines={2} style={{ flex: 1, color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 11 }}>
          {connection}
        </Text>
      </View>
      <View className="absolute bottom-2 right-2 rounded-md bg-white/95 px-2 py-1">
        <Text style={{ color: colors.darkBlue, fontSize: 9, fontFamily: typography.family.semiBold }}>
          © OpenStreetMap contributors
        </Text>
      </View>
    </View>
  );
}
