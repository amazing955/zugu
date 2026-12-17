import { useEffect, useState } from "react";
import { Linking, Modal, Pressable, ScrollView, Text, View } from "react-native";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppCard } from "../cards/AppCard";
import { ErrorState } from "../common/ErrorState";
import { PrimaryButton } from "../common/PrimaryButton";
import { SecondaryButton } from "../common/SecondaryButton";
import { TextInputField } from "../common/TextInputField";
import { getRiderProfile } from "../../services/api/riders";
import {
  acceptTrip,
  completeTrip,
  confirmCashPayment,
  declineTrip,
  getAvailableTrips,
  getRiderTripHistory,
  getRiderTrips,
  isActiveTrip,
  markTripArrived,
  startTrip,
  tripQueryKeys,
  verifyTripPin,
  type Trip,
} from "../../services/api/trips";
import { colors, spacing, typography } from "../../theme/tokens";
import { TripCard } from "./TripCard";
import { TripLiveMap } from "./TripLiveMap";
import { EmergencyButton } from "./EmergencyButton";
import { TripCommunication } from "./TripCommunication";

type LifecycleAction =
  | { kind: "arrived"; tripId: string }
  | { kind: "verify-pin"; tripId: string; pin: string }
  | { kind: "start"; tripId: string }
  | { kind: "complete"; tripId: string };

export function RiderTripWorkflow() {
  const queryClient = useQueryClient();
  const [pin, setPin] = useState("");
  const [verifiedPinTripId, setVerifiedPinTripId] = useState<string | null>(null);
  const [completeTarget, setCompleteTarget] = useState<Trip | null>(null);

  const profileQuery = useQuery({
    queryKey: ["rider", "profile"],
    queryFn: getRiderProfile,
  });
  const tripsQuery = useQuery({
    queryKey: tripQueryKeys.riderTrips,
    queryFn: getRiderTrips,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 15_000 : false,
  });
  const historyQuery = useQuery({
    queryKey: tripQueryKeys.riderHistory,
    queryFn: getRiderTripHistory,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 15_000 : false,
  });

  const eligible =
    profileQuery.data?.status === "VERIFIED" &&
    profileQuery.data.account_status === "ACTIVE" &&
    profileQuery.data.is_online &&
    profileQuery.data.motorcycle.some((motorcycle) => motorcycle.is_verified);
  const activeTrip = tripsQuery.data?.find((trip) => isActiveTrip(trip.status)) ?? null;

  useEffect(() => {
    // Clear trip-scoped PIN state when the active trip lifecycle changes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (activeTrip?.status !== "ARRIVED") setPin("");
    if (!activeTrip || activeTrip.status !== "ARRIVED") setVerifiedPinTripId(null);
  }, [activeTrip?.trip_id, activeTrip?.status]);

  const availableQuery = useQuery({
    queryKey: tripQueryKeys.riderAvailable,
    queryFn: getAvailableTrips,
    enabled: Boolean(eligible && !activeTrip),
    refetchInterval: 15_000,
  });

  const invalidateTrips = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: tripQueryKeys.riderTrips }),
      queryClient.invalidateQueries({ queryKey: tripQueryKeys.riderHistory }),
      queryClient.invalidateQueries({ queryKey: tripQueryKeys.riderAvailable }),
    ]);
  };

  const acceptMutation = useMutation({
    mutationFn: (tripId: string) => acceptTrip(tripId),
    onSuccess: async () => {
      await invalidateTrips();
    },
  });

  const declineMutation = useMutation({
    mutationFn: (tripId: string) => declineTrip(tripId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: tripQueryKeys.riderAvailable });
    },
  });

  const paymentMutation = useMutation({
    mutationFn: confirmCashPayment,
    onSuccess: async () => {
      await invalidateTrips();
    },
  });

  const lifecycleMutation = useMutation<Trip | void, Error, LifecycleAction>({
    mutationFn: async (action) => {
      switch (action.kind) {
        case "arrived":
          return markTripArrived(action.tripId);
        case "verify-pin":
          await verifyTripPin(action.tripId, action.pin);
          return;
        case "start":
          return startTrip(action.tripId);
        case "complete":
          return completeTrip(action.tripId);
      }
    },
    onSuccess: async (_result, action) => {
      if (action.kind === "verify-pin") {
        setVerifiedPinTripId(action.tripId);
        setPin("");
      }
      if (action.kind === "start" || action.kind === "complete") {
        setVerifiedPinTripId(null);
      }
      if (action.kind === "complete") setCompleteTarget(null);
      await invalidateTrips();
    },
  });

  const historyTrips = historyQuery.data?.filter((trip) => !isActiveTrip(trip.status)) ?? [];
  const availableTrips = availableQuery.data;

  function verifyPin(trip: Trip) {
    if (!/^\d{6}$/.test(pin)) return;
    lifecycleMutation.mutate({ kind: "verify-pin", tripId: trip.trip_id, pin });
  }

  return (
    <>
      <ScrollView
        className="flex-1"
        contentContainerStyle={{
          padding: spacing.lg,
          paddingBottom: spacing.xl,
          gap: spacing.md,
        }}
        showsVerticalScrollIndicator={false}
      >
        {!eligible ? (
          <AppCard>
            <Text style={styles.heading}>Rider verification required</Text>
            <Text style={styles.body}>
              Go online after verification to receive requests. Only verified, active riders with a verified motorcycle can accept trips.
            </Text>
            {profileQuery.isError ? (
              <Text style={styles.error}>{profileQuery.error.message}</Text>
            ) : null}
            <Text className="mt-2" style={styles.meta}>
              Allow background location while online so ZUGU can keep your position updated during dispatch and active rides, even when you switch apps.
            </Text>
          </AppCard>
        ) : null}

        {tripsQuery.isError ? (
          <ErrorState
            title="Could not load rider trips"
            message={tripsQuery.error instanceof Error ? tripsQuery.error.message : "Try again."}
            onRetry={() => void tripsQuery.refetch()}
          />
        ) : null}
        {tripsQuery.isLoading ? <Text style={styles.meta}>Loading your trips...</Text> : null}

        <Text style={styles.heading}>Active trip</Text>
        {activeTrip ? (
          <TripCard trip={activeTrip} showPassenger>
            <TripLiveMap trip={activeTrip} mode="share" />
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={activeTrip.status === "IN_PROGRESS" ? "Navigate to passenger destination" : "Navigate to passenger pickup"}
              onPress={() => {
                const destination = activeTrip.status === "IN_PROGRESS"
                  ? `${activeTrip.destination_latitude},${activeTrip.destination_longitude}`
                  : `${activeTrip.pickup_latitude},${activeTrip.pickup_longitude}`;
                void Linking.openURL(`https://www.google.com/maps/dir/?api=1&destination=${destination}&travelmode=driving&dir_action=navigate`).catch(() => undefined);
              }}
              style={({ pressed }) => ({
                minHeight: 50,
                width: "100%",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: 999,
                backgroundColor: "#078447",
                borderWidth: 1,
                borderColor: "#078447",
                elevation: 3,
                opacity: pressed ? 0.88 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                {activeTrip.status === "IN_PROGRESS" ? "Navigate to passenger destination" : "Navigate to passenger pickup"}
              </Text>
            </Pressable>
            <EmergencyButton tripId={activeTrip.trip_id} />
            <TripCommunication trip={activeTrip} viewerRole="RIDER" />
            {activeTrip.status === "ACCEPTED" ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Mark arrived"
                accessibilityState={{ disabled: lifecycleMutation.isPending, busy: lifecycleMutation.isPending }}
                disabled={lifecycleMutation.isPending}
                onPress={() => lifecycleMutation.mutate({ kind: "arrived", tripId: activeTrip.trip_id })}
                style={({ pressed }) => ({
                  minHeight: 50,
                  width: "100%",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: 999,
                  backgroundColor: "#078447",
                  borderWidth: 1,
                  borderColor: "#078447",
                  elevation: 3,
                  opacity: lifecycleMutation.isPending ? 0.65 : pressed ? 0.88 : 1,
                })}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                  {lifecycleMutation.isPending ? "Marking arrived..." : "Mark arrived"}
                </Text>
              </Pressable>
            ) : null}

            {activeTrip.status === "ARRIVED" ? (
              <>
                <TextInputField
                  label="Passenger trip PIN"
                  value={pin}
                  onChangeText={setPin}
                  keyboardType="number-pad"
                  maxLength={6}
                  placeholder="6-digit PIN"
                  autoComplete="one-time-code"
                  textContentType="oneTimeCode"
                />
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Verify PIN"
                  accessibilityState={{ disabled: !/^\d{6}$/.test(pin) || lifecycleMutation.isPending, busy: lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "verify-pin" }}
                  onPress={() => verifyPin(activeTrip)}
                  disabled={!/^\d{6}$/.test(pin) || lifecycleMutation.isPending}
                  style={({ pressed }) => ({
                    minHeight: 50,
                    width: "100%",
                    alignItems: "center",
                    justifyContent: "center",
                    borderRadius: 999,
                    backgroundColor: "#078447",
                    borderWidth: 1,
                    borderColor: "#078447",
                    elevation: 3,
                    opacity: pressed || (!/^\d{6}$/.test(pin) || lifecycleMutation.isPending) ? 0.75 : 1,
                  })}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                    {lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "verify-pin" ? "Verifying PIN..." : "Verify PIN"}
                  </Text>
                </Pressable>
                {verifiedPinTripId === activeTrip.trip_id ? (
                  <Text style={styles.success}>PIN verified. You can start the trip.</Text>
                ) : null}
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Start trip (PIN required)"
                  accessibilityState={{ disabled: lifecycleMutation.isPending, busy: lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "start" }}
                  onPress={() => lifecycleMutation.mutate({ kind: "start", tripId: activeTrip.trip_id })}
                  disabled={lifecycleMutation.isPending}
                  style={({ pressed }) => ({
                    minHeight: 50,
                    width: "100%",
                    alignItems: "center",
                    justifyContent: "center",
                    borderRadius: 999,
                    backgroundColor: "#078447",
                    borderWidth: 1,
                    borderColor: "#078447",
                    elevation: 3,
                    opacity: pressed || lifecycleMutation.isPending ? 0.75 : 1,
                  })}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                    {lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "start" ? "Starting trip..." : "Start trip (PIN required)"}
                  </Text>
                </Pressable>
              </>
            ) : null}

            {activeTrip.status === "IN_PROGRESS" ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Complete trip"
                onPress={() => setCompleteTarget(activeTrip)}
                style={({ pressed }) => ({
                  minHeight: 50,
                  width: "100%",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: 999,
                  backgroundColor: "#078447",
                  borderWidth: 1,
                  borderColor: "#078447",
                  elevation: 3,
                  opacity: pressed ? 0.88 : 1,
                })}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                  Complete trip
                </Text>
              </Pressable>
            ) : null}
            {lifecycleMutation.isError ? (
              <Text style={styles.error}>{lifecycleMutation.error.message}</Text>
            ) : null}
          </TripCard>
        ) : !tripsQuery.isLoading && !tripsQuery.isError ? (
          <View className="rounded-2xl bg-white px-5 py-6">
            <Text style={styles.body}>No active trip assigned.</Text>
          </View>
        ) : null}

        {!activeTrip ? (
          <>
            <Text style={styles.heading}>Available requests</Text>
            {!eligible && profileQuery.isLoading ? (
              <Text style={styles.meta}>Checking rider eligibility...</Text>
            ) : null}
            {availableQuery.isLoading ? <Text style={styles.meta}>Loading requests...</Text> : null}
            {availableQuery.isError ? (
              <ErrorState
                title="Could not load requests"
                message={availableQuery.error instanceof Error ? availableQuery.error.message : "Try again."}
                onRetry={() => void availableQuery.refetch()}
              />
            ) : null}
            {!availableQuery.isLoading && !availableQuery.isError && eligible && availableQuery.data?.length === 0 ? (
              <View className="rounded-2xl bg-white px-5 py-6">
                <Text style={styles.body}>No available requests at the moment.</Text>
              </View>
            ) : null}
            {availableTrips?.map((trip) => (
              <TripCard key={trip.trip_id} trip={trip} showPassenger>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Accept request"
                  accessibilityState={{
                    disabled: acceptMutation.isPending || declineMutation.isPending,
                    busy: acceptMutation.isPending && acceptMutation.variables === trip.trip_id,
                  }}
                  onPress={() => acceptMutation.mutate(trip.trip_id)}
                  disabled={acceptMutation.isPending || declineMutation.isPending}
                  style={({ pressed }) => ({
                    minHeight: 50,
                    width: "100%",
                    alignItems: "center",
                    justifyContent: "center",
                    borderRadius: 999,
                    backgroundColor: "#078447",
                    borderWidth: 1,
                    borderColor: "#078447",
                    elevation: 3,
                    opacity: acceptMutation.isPending || declineMutation.isPending ? 0.65 : pressed ? 0.88 : 1,
                  })}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                    {acceptMutation.isPending && acceptMutation.variables === trip.trip_id ? "Accepting..." : "Accept request"}
                  </Text>
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Decline request"
                  accessibilityState={{ disabled: acceptMutation.isPending || declineMutation.isPending, busy: declineMutation.isPending && declineMutation.variables === trip.trip_id }}
                  onPress={() => declineMutation.mutate(trip.trip_id)}
                  disabled={acceptMutation.isPending || declineMutation.isPending}
                  style={({ pressed }) => ({
                    minHeight: 50,
                    width: "100%",
                    alignItems: "center",
                    justifyContent: "center",
                    borderRadius: 999,
                    backgroundColor: "#078447",
                    borderWidth: 1,
                    borderColor: "#078447",
                    elevation: 3,
                    opacity: acceptMutation.isPending || declineMutation.isPending ? 0.65 : pressed ? 0.88 : 1,
                  })}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                    {declineMutation.isPending && declineMutation.variables === trip.trip_id ? "Declining..." : "Decline request"}
                  </Text>
                </Pressable>
                {declineMutation.isError && declineMutation.variables === trip.trip_id ? (
                  <Text style={styles.error}>{declineMutation.error.message}</Text>
                ) : null}
                {acceptMutation.isError && acceptMutation.variables === trip.trip_id ? (
                  <Text style={styles.error}>{acceptMutation.error.message}</Text>
                ) : null}
              </TripCard>
            ))}
            <Text style={styles.meta}>
              Acceptance uses the backend-selected verified primary motorcycle, or its first verified motorcycle. It can reject a request already taken by another rider.
            </Text>
          </>
        ) : null}

        <View className="mt-2 flex-row items-center justify-between">
          <Text style={styles.heading}>Trip history</Text>
          {historyQuery.isLoading ? <Text style={styles.meta}>Loading...</Text> : null}
        </View>
        {historyQuery.isError ? (
          <ErrorState
            title="Could not load trip history"
            message={historyQuery.error instanceof Error ? historyQuery.error.message : "Try again."}
            onRetry={() => void historyQuery.refetch()}
          />
        ) : null}
        {!historyQuery.isLoading && !historyQuery.isError && historyTrips.length === 0 ? (
          <View className="rounded-2xl bg-white px-5 py-6">
            <Text style={styles.body}>Completed and past trips will appear here.</Text>
          </View>
        ) : null}
        {historyTrips.map((trip) => (
          <TripCard key={trip.trip_id} trip={trip} showPassenger>
            {trip.status === "COMPLETED" && trip.payment_method === "CASH" && trip.payment_status !== "PAID" ? (
              <>
                <Text style={styles.meta}>Collect UGX {Number(trip.final_fare ?? trip.estimated_fare).toLocaleString()} from the passenger, then confirm cash received.</Text>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Confirm cash received"
                  accessibilityState={{
                    disabled: paymentMutation.isPending,
                    busy: paymentMutation.isPending && paymentMutation.variables === trip.trip_id,
                  }}
                  onPress={() => paymentMutation.mutate(trip.trip_id)}
                  disabled={paymentMutation.isPending}
                  style={({ pressed }) => ({
                    minHeight: 50,
                    width: "100%",
                    borderRadius: 999,
                    borderWidth: 1,
                    borderColor: "#078447",
                    backgroundColor: "#078447",
                    alignItems: "center",
                    justifyContent: "center",
                    paddingHorizontal: spacing.lg,
                    opacity: paymentMutation.isPending ? 0.65 : pressed ? 0.85 : 1,
                    elevation: 3,
                  })}
                >
                  <Text style={{ color: "#FFFFFF", fontFamily: typography.family.bold, fontSize: 14 }}>
                    {paymentMutation.isPending && paymentMutation.variables === trip.trip_id
                      ? "Confirming payment..."
                      : "Confirm cash received"}
                  </Text>
                </Pressable>
                {paymentMutation.isError && paymentMutation.variables === trip.trip_id ? (
                  <Text style={styles.error}>{paymentMutation.error.message}</Text>
                ) : null}
              </>
            ) : trip.payment_status === "PAID" ? (
              <Text style={styles.success}>Payment confirmed</Text>
            ) : null}
          </TripCard>
        ))}
      </ScrollView>

      <Modal
        visible={Boolean(completeTarget)}
        transparent
        animationType="fade"
        onRequestClose={() => setCompleteTarget(null)}
      >
        <View className="flex-1 justify-center bg-black/40 px-5">
          <View className="gap-4 rounded-2xl bg-white p-5">
            <Text style={styles.heading}>Complete this trip?</Text>
            <Text style={styles.body}>
              The backend will mark the trip completed and return the final trip details and fare.
            </Text>
            {lifecycleMutation.isError ? (
              <Text style={styles.error}>{lifecycleMutation.error.message}</Text>
            ) : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Confirm completion"
              accessibilityState={{ disabled: lifecycleMutation.isPending, busy: lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "complete" }}
              disabled={lifecycleMutation.isPending}
              onPress={() => {
                if (completeTarget) {
                  lifecycleMutation.mutate({ kind: "complete", tripId: completeTarget.trip_id });
                }
              }}
              style={({ pressed }) => ({
                minHeight: 50,
                width: "100%",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: 999,
                backgroundColor: "#078447",
                borderWidth: 1,
                borderColor: "#078447",
                elevation: 3,
                opacity: pressed || lifecycleMutation.isPending ? 0.75 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                {lifecycleMutation.isPending && lifecycleMutation.variables?.kind === "complete" ? "Completing trip..." : "Confirm completion"}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              disabled={lifecycleMutation.isPending}
              onPress={() => setCompleteTarget(null)}
              className="items-center py-2"
            >
              <Text style={styles.link}>Continue trip</Text>
            </Pressable>
          </View>
        </View>
      </Modal>
    </>
  );
}

const styles = {
  heading: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 17 },
  body: { color: colors.text, fontFamily: typography.family.medium, fontSize: 12, lineHeight: 18 },
  meta: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 16 },
  link: { color: colors.blue, fontFamily: typography.family.bold, fontSize: 12 },
  error: { color: colors.red, fontFamily: typography.family.semiBold, fontSize: 12 },
  success: { color: colors.green, fontFamily: typography.family.semiBold, fontSize: 12 },
};
