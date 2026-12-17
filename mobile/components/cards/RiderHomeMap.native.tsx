import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, Text, View } from "react-native";
import MapView, { Marker, Polyline, UrlTile, type Region } from "react-native-maps";
import * as Location from "expo-location";
import { AppIcon } from "../common/Icon";
import { colors, radii, typography } from "../../theme/tokens";

type Coordinates = { latitude: number; longitude: number };

interface Props {
  target?: Coordinates | null;
  targetLabel?: string;
}

const DEFAULT_REGION: Region = {
  latitude: 0.3476,
  longitude: 32.5825,
  latitudeDelta: 0.08,
  longitudeDelta: 0.08,
};

export function RiderHomeMap({ target = null, targetLabel }: Props) {
  const map = useRef<MapView>(null);
  const [position, setPosition] = useState<Coordinates | null>(null);
  const [permissionMessage, setPermissionMessage] = useState("Finding your current location...");
  const [route, setRoute] = useState<Coordinates[]>([]);
  const [openingNavigation, setOpeningNavigation] = useState(false);

  useEffect(() => {
    let mounted = true;
    let subscription: Location.LocationSubscription | null = null;

    void (async () => {
      try {
        const permission = await Location.requestForegroundPermissionsAsync();
        if (!mounted) return;
        if (permission.status !== "granted") {
          setPermissionMessage("Allow location access to show your position on the map.");
          return;
        }
        const current = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
        if (!mounted) return;
        const point = { latitude: current.coords.latitude, longitude: current.coords.longitude };
        setPosition(point);
        setPermissionMessage("Your current location");
        subscription = await Location.watchPositionAsync(
          { accuracy: Location.Accuracy.Balanced, timeInterval: 10000, distanceInterval: 15 },
          (update) => {
            if (!mounted) return;
            setPosition({ latitude: update.coords.latitude, longitude: update.coords.longitude });
          },
        );
      } catch {
        if (mounted) setPermissionMessage("Your location is temporarily unavailable.");
      }
    })();

    return () => {
      mounted = false;
      subscription?.remove();
    };
  }, []);

  useEffect(() => {
    if (!position || !target) {
      setRoute([]);
      return;
    }
    let cancelled = false;
    const url = `https://router.project-osrm.org/route/v1/driving/${position.longitude},${position.latitude};${target.longitude},${target.latitude}?overview=full&geometries=geojson`;
    void fetch(url)
      .then((response) => {
        if (!response.ok) throw new Error("Route unavailable");
        return response.json();
      })
      .then((payload: { routes?: { geometry?: { coordinates?: [number, number][] } }[] }) => {
        const coordinates = payload.routes?.[0]?.geometry?.coordinates;
        if (!cancelled && coordinates?.length) {
          setRoute(coordinates.map(([longitude, latitude]) => ({ latitude, longitude })));
        }
      })
      .catch(() => {
        if (!cancelled) setRoute([]);
      });
    return () => { cancelled = true; };
  }, [position?.latitude, position?.longitude, target?.latitude, target?.longitude]);

  useEffect(() => {
    const points = [position, target].filter((point): point is Coordinates => Boolean(point));
    if (points.length > 1) {
      map.current?.fitToCoordinates(points, {
        edgePadding: { top: 65, right: 55, bottom: 65, left: 55 },
        animated: true,
      });
    } else if (position) {
      map.current?.animateToRegion({ ...position, latitudeDelta: 0.012, longitudeDelta: 0.012 }, 450);
    }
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

  const region = position
    ? { ...position, latitudeDelta: 0.025, longitudeDelta: 0.025 }
    : DEFAULT_REGION;

  return (
    <View style={{ height: 270, borderRadius: 24, overflow: "hidden", backgroundColor: "#E5ECE8", borderWidth: 1, borderColor: colors.border }}>
      <MapView
        ref={map}
        style={{ flex: 1 }}
        initialRegion={region}
        mapType="none"
        showsCompass
        showsScale
        showsUserLocation={Boolean(position)}
        showsMyLocationButton
        toolbarEnabled={false}
      >
        <UrlTile urlTemplate="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maximumZ={19} tileSize={256} shouldReplaceMapContent />
        {position ? (
          <Marker coordinate={position} title="Your boda location" anchor={{ x: 0.5, y: 0.5 }}>
            <View style={{ width: 48, height: 48, borderRadius: 24, alignItems: "center", justifyContent: "center", backgroundColor: "#078447", borderWidth: 3, borderColor: "#FFFFFF", elevation: 6, shadowColor: "#000000", shadowOpacity: 0.22, shadowRadius: 5 }}>
              <Text style={{ fontSize: 25 }}>🏍️</Text>
            </View>
          </Marker>
        ) : null}
        {target ? (
          <Marker coordinate={target} title={targetLabel || "Passenger pickup"} anchor={{ x: 0.5, y: 0.5 }}>
            <View style={{ width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: "#FFFFFF", borderWidth: 3, borderColor: "#078447", elevation: 5, shadowColor: "#000000", shadowOpacity: 0.2, shadowRadius: 4 }}>
              <Text style={{ fontSize: 23 }}>👤</Text>
            </View>
          </Marker>
        ) : null}
        {route.length > 1 ? <Polyline coordinates={route} strokeColor={colors.green} strokeWidth={5} /> : null}
      </MapView>

      <View style={{ position: "absolute", top: 12, left: 12, right: 12, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 12, paddingVertical: 10, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.96)" }}>
        <View style={{ width: 9, height: 9, borderRadius: 5, backgroundColor: position ? colors.green : "#D97706" }} />
        <View style={{ flex: 1 }}>
          <Text style={{ color: colors.text, fontFamily: typography.family.bold, fontSize: 11 }}>{target ? "Route to your next stop" : "Your rider map"}</Text>
          <Text numberOfLines={1} style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>{target ? targetLabel : permissionMessage}</Text>
        </View>
        {!position ? <ActivityIndicator size="small" color={colors.green} /> : null}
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
