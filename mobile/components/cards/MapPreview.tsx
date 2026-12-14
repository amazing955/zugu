import { Text, View } from "react-native";
import MapView, { Marker, UrlTile } from "react-native-maps";
import { colors, radii, typography } from "../../theme/tokens";

const UGANDA_REGION = {
  latitude: 0.3476,
  longitude: 32.5825,
  latitudeDelta: 0.035,
  longitudeDelta: 0.035,
};

export function MapPreview({ label }: { label: string }) {
  return (
    <View className="flex-1 overflow-hidden" style={{ backgroundColor: "#DCE7E8" }}>
      <MapView
        initialRegion={UGANDA_REGION}
        mapType="none"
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
        <Marker coordinate={UGANDA_REGION} title="Kampala" description={label} />
      </MapView>
      <View
        className="absolute left-3 right-3 top-3 px-3 py-2"
        style={{ backgroundColor: "rgba(255,255,255,0.94)", borderRadius: radii.sm }}
      >
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 11 }}>
          {label} · OpenStreetMap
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
