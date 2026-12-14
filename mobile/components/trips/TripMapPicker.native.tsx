import { useEffect, useRef } from "react";
import { Text, View } from "react-native";
import MapView, { Marker, UrlTile } from "react-native-maps";
import { colors, radii, typography } from "../../theme/tokens";
import type { MapPoint } from "./mapTypes";

export function TripMapPicker({
  target,
  pickup,
  destination,
  onSelect,
}: {
  target: "pickup" | "destination";
  pickup: MapPoint | null;
  destination: MapPoint | null;
  onSelect: (point: MapPoint) => void;
}) {
  const map = useRef<MapView>(null);
  const active = target === "pickup" ? pickup : destination;
  const fallback = pickup ?? destination ?? { latitude: 0.3476, longitude: 32.5825 };

  useEffect(() => {
    if (!active) return;
    map.current?.animateToRegion(
      { ...active, latitudeDelta: 0.02, longitudeDelta: 0.02 },
      350,
    );
  }, [active?.latitude, active?.longitude]);

  return (
    <View className="overflow-hidden" style={{ flex: 1 }}>
      <MapView
        ref={map}
        initialRegion={{
          ...fallback,
          latitudeDelta: 0.035,
          longitudeDelta: 0.035,
        }}
        mapType="none"
        onPress={(event) => onSelect(event.nativeEvent.coordinate)}
        style={{ flex: 1 }}
        rotateEnabled={false}
        pitchEnabled={false}
        showsCompass={false}
      >
        <UrlTile
          urlTemplate="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maximumZ={19}
          tileSize={256}
          shouldReplaceMapContent
        />
        {pickup ? (
          <Marker coordinate={pickup} title="Pickup" pinColor={colors.blue} />
        ) : null}
        {destination ? (
          <Marker coordinate={destination} title="Destination" pinColor={colors.orange} />
        ) : null}
      </MapView>
      <View
        pointerEvents="none"
        className="absolute left-2 right-2 top-[60px] px-3 py-2"
        style={{ backgroundColor: "rgba(255,255,255,0.94)", borderRadius: radii.sm }}
      >
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 11 }}>
          Tap the map to set the {target} pin
        </Text>
      </View>
      <View className="absolute bottom-2 right-2 rounded-md bg-white/95 px-2 py-1">
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 9 }}>
          © OpenStreetMap contributors
        </Text>
      </View>
    </View>
  );
}
