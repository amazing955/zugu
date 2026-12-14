import { useState } from "react";
import { Alert, Pressable, Text } from "react-native";
import * as Location from "expo-location";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { triggerEmergency } from "../../services/api/emergency";
import { colors, typography } from "../../theme/tokens";

export function EmergencyButton({ tripId }: { tripId: string }) {
  const queryClient = useQueryClient();
  const [locating, setLocating] = useState(false);
  const emergency = useMutation({
    mutationFn: triggerEmergency,
    onSuccess: async (alert) => {
      await queryClient.invalidateQueries({ queryKey: ["emergency", "my-alerts"] });
      Alert.alert(
        "Emergency alert sent",
        `ZUGU support has received your SOS. Reference: ${alert.emergency_reference}`,
      );
    },
    onError: (error) => {
      Alert.alert("SOS could not be sent", error instanceof Error ? error.message : "Try again or call local emergency services.");
    },
  });

  async function sendEmergency() {
    setLocating(true);
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== "granted") {
        Alert.alert("Location permission needed", "Allow location access so responders can see where you are.");
        return;
      }
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
      emergency.mutate({
        trip_id: tripId,
        category: "OTHER",
        description: "Emergency SOS sent from an active ZUGU trip.",
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        location_accuracy: position.coords.accuracy ?? undefined,
        recorded_at: new Date(position.timestamp).toISOString(),
      });
    } catch (error) {
      Alert.alert("Location unavailable", error instanceof Error ? error.message : "Could not read your location.");
    } finally {
      setLocating(false);
    }
  }

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Send emergency SOS"
      disabled={locating || emergency.isPending}
      onPress={() => Alert.alert(
        "Send emergency SOS?",
        "This will alert ZUGU safety support and share your current location with your active trip.",
        [
          { text: "Cancel", style: "cancel" },
          { text: "Send SOS", style: "destructive", onPress: () => void sendEmergency() },
        ],
      )}
      style={({ pressed }) => ({
        minHeight: 46,
        borderRadius: 14,
        backgroundColor: "#B42318",
        alignItems: "center",
        justifyContent: "center",
        opacity: pressed || locating || emergency.isPending ? 0.7 : 1,
      })}
    >
      <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 12 }}>
        {locating || emergency.isPending ? "Sending SOS..." : "Emergency SOS"}
      </Text>
    </Pressable>
  );
}
