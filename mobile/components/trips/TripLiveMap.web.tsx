import { Text, View } from "react-native";
import { colors, radii, typography } from "../../theme/tokens";
import type { Trip } from "../../services/api/trips";

export function TripLiveMap({ trip, mode }: { trip: Trip; mode: "share" | "follow" }) {
  return (
    <View
      className="items-center justify-center gap-2 p-5"
      style={{ minHeight: 190, borderRadius: radii.lg, backgroundColor: "#DCE7E8" }}
    >
      <Text style={{ fontSize: 36 }}>🏍️</Text>
      <Text style={{ color: colors.darkBlue, fontFamily: typography.family.bold, fontSize: 13 }}>
        ZUGU live ride tracking
      </Text>
      <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, textAlign: "center" }}>
        {mode === "share" ? "Your location is shared while this screen is open." : "Waiting for the rider's GPS location."}
      </Text>
      <Text style={{ color: colors.muted, fontSize: 10 }}>Trip {trip.trip_id}</Text>
    </View>
  );
}
