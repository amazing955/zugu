import { useEffect, useRef, useState } from "react";
import { Animated, Easing, Modal, Pressable, ScrollView, Text, View } from "react-native";
import * as Location from "expo-location";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { StatusBar } from "expo-status-bar";
import { SafeAreaView } from "react-native-safe-area-context";
import { router } from "expo-router";

import { AppCard } from "../../components/cards/AppCard";
import { RiderHomeMap } from "../../components/cards/RiderHomeMap";
import { AppIcon } from "../../components/common/Icon";
import { BrandLogo } from "../../components/common/BrandLogo";
import { PrimaryButton } from "../../components/common/PrimaryButton";
import { StatusBadge } from "../../components/common/StatusBadge";
import { getRiderProfile, setRiderAvailability, updateRiderLocation } from "../../services/api/riders";
import { colors, radii, spacing, typography } from "../../theme/tokens";
import { getAvailableTrips, getRiderTripDashboard, getRiderTrips, isActiveTrip, tripQueryKeys } from "../../services/api/trips";
import { isRiderBackgroundLocationRunning, startRiderBackgroundLocation, stopRiderBackgroundLocation } from "../../services/location/riderBackgroundLocation";

export default function RiderDashboard() {
  const queryClient = useQueryClient();
  const motorcycleTravel = useRef(new Animated.Value(-150)).current;
  const [viewedRequestId, setViewedRequestId] = useState<string | null>(null);
  const riderProfile = useQuery({
    queryKey: ["rider", "profile"],
    queryFn: getRiderProfile,
  });
  const riderDashboard = useQuery({
    queryKey: ["trips", "rider", "dashboard"],
    queryFn: getRiderTripDashboard,
    refetchInterval: 30_000,
  });
  const riderTrips = useQuery({
    queryKey: ["trips", "rider", "all"],
    queryFn: getRiderTrips,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 10_000 : 30_000,
  });
  const activeTrip = riderTrips.data?.find((trip) => isActiveTrip(trip.status)) ?? null;
  const availableRequests = useQuery({
    queryKey: tripQueryKeys.riderAvailable,
    queryFn: getAvailableTrips,
    enabled: Boolean(riderProfile.data?.is_online && riderProfile.data?.status === "VERIFIED" && !activeTrip),
    refetchInterval: 10_000,
  });
  const firstIncomingRequestId = availableRequests.data?.[0]?.trip_id ?? null;
  const hasIncomingRequest = Boolean(firstIncomingRequestId && !activeTrip && firstIncomingRequestId !== viewedRequestId);
  const navigationTarget = activeTrip
    ? activeTrip.status === "IN_PROGRESS"
      ? { latitude: Number(activeTrip.destination_latitude), longitude: Number(activeTrip.destination_longitude) }
      : { latitude: Number(activeTrip.pickup_latitude), longitude: Number(activeTrip.pickup_longitude) }
    : null;
  const navigationLabel = activeTrip
    ? activeTrip.status === "IN_PROGRESS" ? activeTrip.destination_location : activeTrip.pickup_location
    : undefined;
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
    if (!hasIncomingRequest) {
      motorcycleTravel.setValue(-150);
      return;
    }
    const animation = Animated.loop(
      Animated.sequence([
        Animated.timing(motorcycleTravel, { toValue: 150, duration: 1100, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
        Animated.timing(motorcycleTravel, { toValue: -150, duration: 0, useNativeDriver: true }),
      ]),
    );
    animation.start();
    return () => animation.stop();
  }, [hasIncomingRequest, motorcycleTravel]);

  useEffect(() => {
    if (!riderProfile.data?.is_online) return;
    let active = true;
    let subscription: Location.LocationSubscription | null = null;
    let heartbeat: ReturnType<typeof setInterval> | null = null;

    const refreshRiderLocation = async () => {
      try {
        const current = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
        if (active) {
          await updateRiderLocation(current.coords.latitude, current.coords.longitude);
        }
      } catch {
        // Keep the rider online; the next heartbeat/location event retries.
      }
    };

    void (async () => {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (!active || permission.status !== "granted") return;

      // Keep the server-side location fresh even when the rider is stationary.
      await refreshRiderLocation();
      if (!active) return;
      heartbeat = setInterval(() => void refreshRiderLocation(), 30_000);

      subscription = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.Balanced, timeInterval: 10000, distanceInterval: 0 },
        (position) => {
          void updateRiderLocation(position.coords.latitude, position.coords.longitude).catch(() => undefined);
        },
      );

      // Background tracking complements the foreground heartbeat; it must not
      // prevent the foreground heartbeat from running while the dashboard is open.
      void startRiderBackgroundLocation().catch(() => false);
    })().catch(() => undefined);

    return () => {
      active = false;
      subscription?.remove();
      if (heartbeat) clearInterval(heartbeat);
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
        <View className="flex-row items-center justify-between">
          <View>
            <Text style={{ color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 18 }}>
              {activeTrip ? "Your next stop" : "Your location"}
            </Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 3 }}>
              {activeTrip ? "Live route for your active passenger trip" : "Live map · Your position updates while you work"}
            </Text>
          </View>
          <View style={{ backgroundColor: colors.greenLight, borderRadius: 99, paddingHorizontal: 10, paddingVertical: 6 }}>
            <Text style={{ color: colors.green, fontFamily: typography.family.bold, fontSize: 10 }}>
              {activeTrip ? "ACTIVE RIDE" : riderProfile.data?.is_online ? "LIVE LOCATION" : "MAP"}
            </Text>
          </View>
        </View>

        <RiderHomeMap target={navigationTarget} targetLabel={navigationLabel} />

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
          </View>
          <Pressable
            accessibilityRole="switch"
            accessibilityLabel="Rider availability"
            accessibilityState={{
              checked: Boolean(riderProfile.data?.is_online),
              disabled: !verifiedAndActive || availabilityMutation.isPending,
              busy: availabilityMutation.isPending,
            }}
            onPress={() => void toggleAvailability()}
            disabled={!verifiedAndActive || availabilityMutation.isPending}
            className="mt-4 w-full flex-row items-center justify-between rounded-full px-5 py-3"
            style={({ pressed }) => ({
              minHeight: 54,
              backgroundColor: riderProfile.data?.is_online ? colors.green : colors.background,
              borderWidth: 1,
              borderColor: riderProfile.data?.is_online ? colors.green : colors.border,
              opacity: !verifiedAndActive ? 0.55 : pressed ? 0.78 : 1,
            })}
          >
            <Text style={{
              color: riderProfile.data?.is_online ? colors.white : colors.text,
              fontFamily: typography.family.extraBold,
              fontSize: 13,
            }}>
              {availabilityMutation.isPending
                ? "Updating availability..."
                : riderProfile.data?.is_online ? "ONLINE · Tap to go offline" : "OFFLINE · Tap to go online"}
            </Text>
            <View style={{
              width: 42,
              height: 26,
              borderRadius: 20,
              padding: 3,
              justifyContent: "center",
              backgroundColor: riderProfile.data?.is_online ? "#D1FAE5" : "#D1D5DB",
            }}>
              <View style={{
                width: 20,
                height: 20,
                borderRadius: 10,
                alignSelf: riderProfile.data?.is_online ? "flex-end" : "flex-start",
                backgroundColor: riderProfile.data?.is_online ? colors.green : colors.white,
              }} />
            </View>
          </Pressable>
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
              <Text style={{ color: colors.muted, fontFamily: typography.family.semiBold, fontSize: 10 }}>You keep (95%)</Text>
              <Text style={{ color: colors.green, fontFamily: typography.family.extraBold, fontSize: 19, marginTop: 4 }}>
                UGX {Number(riderDashboard.data?.rider_net_earnings ?? 0).toLocaleString()}
              </Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 9, marginTop: 5 }}>
                Today: UGX {Number(riderDashboard.data?.today_rider_net_earnings ?? 0).toLocaleString()}
              </Text>
            </View>
            <View className="flex-1 rounded-2xl p-3" style={{ backgroundColor: colors.background }}>
              <Text style={{ color: colors.muted, fontFamily: typography.family.semiBold, fontSize: 10 }}>ZUGU commission (5%)</Text>
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 19, marginTop: 4 }}>
                UGX {Number(riderDashboard.data?.zugu_commission_total ?? 0).toLocaleString()}
              </Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 9, marginTop: 5 }}>
                Today: UGX {Number(riderDashboard.data?.today_zugu_commission ?? 0).toLocaleString()}
              </Text>
            </View>
          </View>
          <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, marginTop: 10 }}>
            Calculated from UGX {Number(riderDashboard.data?.total_gross_fare ?? 0).toLocaleString()} in confirmed paid rides.
          </Text>
          <View className="mt-3 flex-row justify-between">
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>
              {riderDashboard.data?.completed_trips ?? 0} completed rides
            </Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>
              {riderDashboard.data?.paid_trip_count ?? 0} paid rides
            </Text>
          </View>
        </AppCard>



        {activeTrip ? (
          <AppCard>
            <View className="flex-row items-center justify-between">
              <View className="flex-1 pr-3">
                <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
                  {activeTrip.status === "IN_PROGRESS" ? "Passenger destination" : "Passenger pickup"}
                </Text>
                <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, lineHeight: 17, marginTop: 4 }}>
                  {navigationLabel}
                </Text>
              </View>
              <AppIcon name="pin" color={colors.green} size={23} />
            </View>
            <PrimaryButton title="Manage active ride" onPress={() => router.push("/(rider)/trips")} />
          </AppCard>
        ) : (
          <AppCard>
            <View className="flex-row items-center gap-3">
              <View style={{ width: 46, height: 46, borderRadius: 15, backgroundColor: colors.greenLight, alignItems: "center", justifyContent: "center" }}>
                <AppIcon name="bike" color={colors.green} size={24} />
              </View>
              <View className="flex-1">
                <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
                  Ready for a passenger?
                </Text>
                <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, lineHeight: 17, marginTop: 3 }}>
                  {riderProfile.data?.is_online ? "Check nearby requests and choose your next ride." : "Go online to start receiving nearby passenger requests."}
                </Text>
              </View>
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={verifiedAndActive ? "Find passenger requests" : "Complete rider verification"}
              onPress={() => router.push(verifiedAndActive ? "/(rider)/trips" : "/(rider)/profile")}
              style={({ pressed }) => ({
                minHeight: 50,
                width: "100%",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: radii.pill,
                backgroundColor: "#078447",
                borderWidth: 1,
                borderColor: "#078447",
                elevation: 3,
                opacity: pressed ? 0.88 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                {verifiedAndActive ? "Find passenger requests" : "Complete rider verification"}
              </Text>
            </Pressable>
          </AppCard>
        )}


      </ScrollView>

      <Modal visible={hasIncomingRequest} animationType="fade" statusBarTranslucent onRequestClose={() => undefined}>
        <SafeAreaView className="flex-1 items-center justify-center px-7" style={{ backgroundColor: colors.green }}>
          <View style={{ position: "absolute", width: 320, height: 320, borderRadius: 160, backgroundColor: "#0A6C3D", top: -110, right: -120 }} />
          <View style={{ position: "absolute", width: 260, height: 260, borderRadius: 130, backgroundColor: "#0A6C3D", bottom: -100, left: -110 }} />
          <Text style={{ color: "#D1FAE5", fontFamily: typography.family.extraBold, fontSize: 12, letterSpacing: 2 }}>ZUGU · NEW RIDE</Text>
          <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 31, textAlign: "center", marginTop: 18 }}>
            A passenger needs a ride!
          </Text>
          <Text style={{ color: "#D1FAE5", fontFamily: typography.family.medium, fontSize: 14, textAlign: "center", lineHeight: 22, marginTop: 12 }}>
            {availableRequests.data?.length ?? 1} {availableRequests.data?.length === 1 ? "new request is" : "new requests are"} waiting nearby. Open your trip page to view the details and respond.
          </Text>
          <View style={{ width: "100%", height: 150, justifyContent: "center", alignItems: "center", overflow: "hidden", marginVertical: 26 }}>
            <Animated.View style={{ transform: [{ translateX: motorcycleTravel }] }}>
              <AppIcon name="bike" color={colors.white} size={94} />
            </Animated.View>
            <View style={{ position: "absolute", bottom: 24, width: "85%", height: 2, backgroundColor: "#B9E8CF", opacity: 0.65 }} />
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="View incoming ride requests and trip history"
            onPress={() => {
              setViewedRequestId(firstIncomingRequestId);
              router.push("/(rider)/trips");
            }}
            style={({ pressed }) => ({ width: "100%", minHeight: 56, borderRadius: 999, backgroundColor: colors.white, alignItems: "center", justifyContent: "center", opacity: pressed ? 0.85 : 1, elevation: 4 })}
          >
            <Text style={{ color: colors.green, fontFamily: typography.family.extraBold, fontSize: 15 }}>View</Text>
          </Pressable>
          <Text style={{ color: "#D1FAE5", fontFamily: typography.family.medium, fontSize: 11, marginTop: 16, textAlign: "center" }}>
            Stay online to receive more passenger requests.
          </Text>
        </SafeAreaView>
      </Modal>
    </SafeAreaView>
  );
}
