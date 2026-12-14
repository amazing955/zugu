import { useEffect } from "react";
import { Pressable, ScrollView, Text, View } from "react-native";
import * as Location from "expo-location";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { StatusBar } from "expo-status-bar";
import { SafeAreaView } from "react-native-safe-area-context";
import { router } from "expo-router";

import { AppCard } from "../../components/cards/AppCard";
import { MapPreview } from "../../components/cards/MapPreview";
import { AppIcon } from "../../components/common/Icon";
import { BrandLogo } from "../../components/common/BrandLogo";
import { PrimaryButton } from "../../components/common/PrimaryButton";
import { StatusBadge } from "../../components/common/StatusBadge";
import { getRiderProfile, setRiderAvailability, updateRiderLocation } from "../../services/api/riders";
import { colors, radii, spacing, typography } from "../../theme/tokens";
import { getRiderTripDashboard } from "../../services/api/trips";
import { isRiderBackgroundLocationRunning, startRiderBackgroundLocation, stopRiderBackgroundLocation } from "../../services/location/riderBackgroundLocation";

export default function RiderDashboard() {
  const queryClient = useQueryClient();
  const riderProfile = useQuery({
    queryKey: ["rider", "profile"],
    queryFn: getRiderProfile,
  });
  const riderDashboard = useQuery({
    queryKey: ["trips", "rider", "dashboard"],
    queryFn: getRiderTripDashboard,
    refetchInterval: 30_000,
  });
  const verifiedAndActive =
    riderProfile.data?.status === "VERIFIED" &&
    riderProfile.data.account_status === "ACTIVE" &&
    riderProfile.data.motorcycle.some((motorcycle) => motorcycle.is_verified);

  const availabilityMutation = useMutation({
    mutationFn: setRiderAvailability,
    onSuccess: async (_result, goingOnline) => {
      if (!goingOnline) await stopRiderBackgroundLocation().catch(() => undefined);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["rider", "profile"] }),
        queryClient.invalidateQueries({ queryKey: ["trips", "rider", "available"] }),
      ]);
    },
    onError: async (_error, goingOnline) => {
      if (goingOnline) await stopRiderBackgroundLocation().catch(() => undefined);
    },
  });

  useEffect(() => {
    if (!riderProfile.data?.is_online) return;
    let active = true;
    let subscription: Location.LocationSubscription | null = null;
    void (async () => {
      const running = await isRiderBackgroundLocationRunning().catch(() => false);
      if (!active || running) return;
      const startedInBackground = await startRiderBackgroundLocation().catch(() => false);
      if (!active || startedInBackground) return;
      const permission = await Location.requestForegroundPermissionsAsync();
      if (!active || permission.status !== "granted") return;
      subscription = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.Balanced, timeInterval: 10000, distanceInterval: 20 },
        (position) => {
          void updateRiderLocation(position.coords.latitude, position.coords.longitude).catch(() => undefined);
        },
      );
    })();
    return () => {
      active = false;
      subscription?.remove();
    };
  }, [riderProfile.data?.is_online]);

  async function toggleAvailability() {
    if (!verifiedAndActive || availabilityMutation.isPending) return;
    const goingOnline = !riderProfile.data?.is_online;
    if (goingOnline) {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== "granted") return;
      const current = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      await updateRiderLocation(current.coords.latitude, current.coords.longitude);
    }
    availabilityMutation.mutate(goingOnline);
  }

  return (
    <SafeAreaView className="flex-1" style={{ backgroundColor: colors.background }} edges={["top"]}>
      <StatusBar style="dark" />
      <View className="flex-row items-center justify-between px-5 pb-4 pt-3">
        <View className="gap-1">
          <BrandLogo size={38} />
          <Text style={{ color: colors.muted, fontFamily: typography.family.extraBold, fontSize: 9, letterSpacing: 1.8 }}>
            RIDER SPACE
          </Text>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open profile"
          onPress={() => router.push("/(rider)/profile")}
          style={({ pressed }) => ({
            width: 44, height: 44, borderRadius: 16, alignItems: "center",
            justifyContent: "center", backgroundColor: colors.white,
            borderWidth: 1, borderColor: colors.border, opacity: pressed ? 0.7 : 1,
          })}
        >
          <AppIcon name="profile" color={colors.text} size={21} />
        </Pressable>
      </View>

      <ScrollView
        className="flex-1"
        contentContainerStyle={{ paddingHorizontal: spacing.lg, paddingBottom: 28, gap: spacing.lg }}
        showsVerticalScrollIndicator={false}
      >
        <View
          style={{
            overflow: "hidden", borderRadius: 26, padding: 22,
            backgroundColor: colors.green,
          }}
        >
          <View style={{ position: "absolute", width: 190, height: 190, borderRadius: 95, right: -70, top: -75, backgroundColor: "#0A6C3D" }} />
          <View className="flex-row items-center justify-between">
            <Text style={{ color: "#B9C9E2", fontFamily: typography.family.bold, fontSize: 11, letterSpacing: 1.2 }}>
              YOUR RIDER STATUS
            </Text>
            <StatusBadge
              label={riderProfile.isLoading ? "Checking" : verifiedAndActive ? "Verified" : riderProfile.data?.status === "UNDER_REVIEW" ? "Under review" : riderProfile.data?.status === "REJECTED" ? "Rejected" : "Action needed"}
              tone={verifiedAndActive ? "green" : "orange"}
            />
          </View>
          <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 25, lineHeight: 32, marginTop: 18 }}>
            {verifiedAndActive ? "Ready for your next ride?" : riderProfile.data?.status === "UNDER_REVIEW" ? "Your application is submitted." : riderProfile.data?.status === "REJECTED" ? "Your application needs attention." : "Let’s get you road-ready."}
          </Text>
          <Text style={{ color: "#C4D0E2", fontFamily: typography.family.medium, fontSize: 12, lineHeight: 19, marginTop: 8 }}>
            {verifiedAndActive
              ? "Check available passenger requests and choose your next trip."
              : riderProfile.data?.status === "UNDER_REVIEW" ? "Our admin team has received your rider details, motorcycle picture and documents. We’ll notify you after the review." : riderProfile.data?.status === "REJECTED" ? "Please open your rider profile and check the administrator feedback." : "Complete your rider and motorcycle verification to start receiving trip requests."}
          </Text>
          <View className="flex-row items-center gap-2 mt-5">
            <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: verifiedAndActive ? "#4ADE9A" : "#F4B34D" }} />
            <Text style={{ color: "#E1EAF6", fontFamily: typography.family.semiBold, fontSize: 11 }}>
              {verifiedAndActive ? "Your account meets the current eligibility checks" : riderProfile.data?.status === "UNDER_REVIEW" ? "Application successfully sent to ZUGU administrators" : "Verification is required before accepting trips"}
            </Text>
          </View>
        </View>

        {riderProfile.isError ? (
          <AppCard style={{ borderColor: "#F5D7D7" }}>
            <Text style={{ color: colors.red, fontFamily: typography.family.bold, fontSize: 13 }}>
              We could not check your rider status.
            </Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 5 }}>
              Open your profile and try refreshing your rider information.
            </Text>
          </AppCard>
        ) : null}

        <AppCard>
          <View className="flex-row items-center justify-between">
            <View className="flex-1 pr-3">
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 16 }}>
                {riderProfile.data?.is_online ? "You are online" : "You are offline"}
              </Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 4, lineHeight: 17 }}>
                {riderProfile.data?.is_online
                  ? "Your location is shared while you are online. Background location keeps rider matching and active-trip tracking working when you switch apps."
                  : "Go online when you are ready to receive passenger requests."}
              </Text>
            </View>
            <StatusBadge
              label={riderProfile.data?.is_online ? "ONLINE" : "OFFLINE"}
              tone={riderProfile.data?.is_online ? "green" : "neutral"}
            />
          </View>
          <PrimaryButton
            title={availabilityMutation.isPending ? "Updating..." : riderProfile.data?.is_online ? "Go offline" : "Go online"}
            onPress={() => void toggleAvailability()}
            disabled={!verifiedAndActive || availabilityMutation.isPending}
            loading={availabilityMutation.isPending}
          />
          {!verifiedAndActive ? (
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 16 }}>
              The availability switch unlocks after an administrator approves your rider profile, documents and motorcycle.
            </Text>
          ) : null}
          {availabilityMutation.isError ? (
            <Text style={{ color: colors.red, fontFamily: typography.family.medium, fontSize: 11 }}>
              {availabilityMutation.error.message}
            </Text>
          ) : null}
        </AppCard>

        <AppCard>
          <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
            Your earnings
          </Text>
          <View className="mt-3 flex-row gap-3">
            <View className="flex-1 rounded-2xl p-3" style={{ backgroundColor: colors.greenLight }}>
              <Text style={{ color: colors.muted, fontFamily: typography.family.semiBold, fontSize: 10 }}>Collected total</Text>
              <Text style={{ color: colors.green, fontFamily: typography.family.extraBold, fontSize: 19, marginTop: 4 }}>
                UGX {Number(riderDashboard.data?.total_recorded_fare ?? 0).toLocaleString()}
              </Text>
            </View>
            <View className="flex-1 rounded-2xl p-3" style={{ backgroundColor: colors.background }}>
              <Text style={{ color: colors.muted, fontFamily: typography.family.semiBold, fontSize: 10 }}>Collected today</Text>
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 19, marginTop: 4 }}>
                UGX {Number(riderDashboard.data?.today_recorded_fare ?? 0).toLocaleString()}
              </Text>
            </View>
          </View>
          <View className="mt-3 flex-row justify-between">
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>
              {riderDashboard.data?.completed_trips ?? 0} completed rides
            </Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>
              {riderDashboard.data?.paid_trip_count ?? 0} paid rides
            </Text>
          </View>
        </AppCard>

        <View className="flex-row items-center justify-between">
          <View>
            <Text style={{ color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 18 }}>
              Around your area
            </Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 3 }}>
              Map preview for your rider workspace
            </Text>
          </View>
          <View style={{ backgroundColor: colors.greenLight, borderRadius: 99, paddingHorizontal: 10, paddingVertical: 6 }}>
            <Text style={{ color: colors.green, fontFamily: typography.family.bold, fontSize: 10 }}>ZUGU MAP</Text>
          </View>
        </View>

        <View className="overflow-hidden" style={{ height: 190, borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border }}>
          <MapPreview label="Map preview" />
          <View className="absolute bottom-3 left-3">
            <StatusBadge label="Map preview" tone="blue" />
          </View>
        </View>

        <AppCard>
          <View className="flex-row items-center gap-3">
            <View style={{ width: 48, height: 48, borderRadius: 16, backgroundColor: colors.lightBlue, alignItems: "center", justifyContent: "center" }}>
              <AppIcon name="bike" color={colors.blue} size={25} />
            </View>
            <View className="flex-1">
              <Text style={{ color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 15 }}>
                Trip requests
              </Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, lineHeight: 17, marginTop: 3 }}>
                View requests, accept a passenger and manage each trip.
              </Text>
            </View>
          </View>
          <View style={{ height: 1, backgroundColor: colors.border, marginVertical: 17 }} />
          <PrimaryButton
            title={verifiedAndActive ? "View available requests" : "Open rider verification"}
            onPress={() => router.push(verifiedAndActive ? "/(rider)/trips" : "/(rider)/profile")}
          />
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push("/(rider)/trips")}
            className="items-center py-3"
          >
            <Text style={{ color: colors.green, fontFamily: typography.family.bold, fontSize: 12 }}>
              View trip activity
            </Text>
          </Pressable>
        </AppCard>
      </ScrollView>
    </SafeAreaView>
  );
}
