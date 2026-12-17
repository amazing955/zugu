import { useState } from "react";
import { Modal, Pressable, ScrollView, Text, View } from "react-native";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorState } from "../common/ErrorState";
import { PrimaryButton } from "../common/PrimaryButton";
import { SecondaryButton } from "../common/SecondaryButton";
import { TextInputField } from "../common/TextInputField";
import {
  cancelTrip,
  getPassengerTripHistory,
  getPassengerTrips,
  isActiveTrip,
  revealTripPin,
  rateTrip,
  tripQueryKeys,
  type Trip,
} from "../../services/api/trips";
import { colors, spacing, typography } from "../../theme/tokens";
import { TripCard } from "./TripCard";
import { TripLiveMap } from "./TripLiveMap";
import { EmergencyButton } from "./EmergencyButton";
import { TripCommunication } from "./TripCommunication";

const CANCELLABLE_STATUSES = new Set(["REQUESTED", "ACCEPTED", "ARRIVED"]);

export function PassengerTripsPanel() {
  const queryClient = useQueryClient();
  const [cancelTarget, setCancelTarget] = useState<Trip | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [pin, setPin] = useState<{ tripId: string; value: string; expiresAt: string } | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [historyFilter, setHistoryFilter] = useState<"COMPLETED" | "CANCELLED">("COMPLETED");
  const [ratingTarget, setRatingTarget] = useState<Trip | null>(null);
  const [ratingScore, setRatingScore] = useState(5);
  const [ratingComment, setRatingComment] = useState("");

  const tripsQuery = useQuery({
    queryKey: tripQueryKeys.passengerTrips,
    queryFn: getPassengerTrips,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 15_000 : false,
  });
  const historyQuery = useQuery({
    queryKey: tripQueryKeys.passengerHistory,
    queryFn: getPassengerTripHistory,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 15_000 : false,
  });

  const invalidateTrips = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: tripQueryKeys.passengerTrips }),
      queryClient.invalidateQueries({ queryKey: tripQueryKeys.passengerHistory }),
    ]);
  };

  const pinMutation = useMutation({
    mutationFn: (tripId: string) => revealTripPin(tripId),
    onSuccess: (result, tripId) => {
      setPin({ tripId, value: result.verification_pin, expiresAt: result.expires_at });
      setFormError(null);
    },
  });

  const cancelMutation = useMutation({
    mutationFn: ({ tripId, reason }: { tripId: string; reason: string }) =>
      cancelTrip(tripId, reason),
    onSuccess: async (_trip, variables) => {
      setCancelTarget(null);
      setCancelReason("");
      setFormError(null);
      if (pin?.tripId === variables.tripId) setPin(null);
      await invalidateTrips();
    },
  });

  const ratingMutation = useMutation({
    mutationFn: ({ tripId, score, comment }: { tripId: string; score: number; comment: string }) =>
      rateTrip(tripId, score, comment),
    onSuccess: async () => {
      setRatingTarget(null);
      setRatingComment("");
      setRatingScore(5);
      await invalidateTrips();
    },
  });

  const activeTrips = tripsQuery.data?.filter((trip) => isActiveTrip(trip.status)) ?? [];
  const historyTrips = historyQuery.data?.filter((trip) => trip.status === historyFilter) ?? [];

  function submitCancellation() {
    const reason = cancelReason.trim();
    if (!cancelTarget) return;
    if (!reason) {
      setFormError("Enter a reason before cancelling the ride.");
      return;
    }
    setFormError(null);
    cancelMutation.mutate({ tripId: cancelTarget.trip_id, reason });
  }

  return (
    <>
      <ScrollView
        className="flex-1"
        contentContainerStyle={{ padding: spacing.lg, paddingBottom: spacing.xl, gap: spacing.md }}
        showsVerticalScrollIndicator={false}
      >
        {tripsQuery.isError ? (
          <ErrorState
            title="Could not load your rides"
            message={tripsQuery.error instanceof Error ? tripsQuery.error.message : "Try again."}
            onRetry={() => void tripsQuery.refetch()}
          />
        ) : null}
        {tripsQuery.isLoading ? <LoadingMessage text="Loading active rides..." /> : null}

        <Text style={styles.heading}>Active rides</Text>
        {!tripsQuery.isLoading && !tripsQuery.isError && activeTrips.length === 0 ? (
          <EmptyMessage text="You do not have an active ride." />
        ) : null}
        {activeTrips.map((trip) => (
          <TripCard key={trip.trip_id} trip={trip}>
            {trip.status !== "REQUESTED" ? (
              <TripLiveMap trip={trip} mode="follow" />
            ) : null}
            <EmergencyButton tripId={trip.trip_id} />
            {trip.status !== "REQUESTED" ? <TripCommunication trip={trip} viewerRole="PASSENGER" /> : null}
            {trip.status === "ACCEPTED" || trip.status === "ARRIVED" ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={pin?.tripId === trip.trip_id ? "Refresh trip PIN" : "Show trip PIN"}
                accessibilityState={{
                  disabled: pinMutation.isPending && pinMutation.variables === trip.trip_id,
                  busy: pinMutation.isPending && pinMutation.variables === trip.trip_id,
                }}
                disabled={pinMutation.isPending && pinMutation.variables === trip.trip_id}
                onPress={() => pinMutation.mutate(trip.trip_id)}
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
                  opacity: pressed || (pinMutation.isPending && pinMutation.variables === trip.trip_id) ? 0.88 : 1,
                })}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                  {pinMutation.isPending && pinMutation.variables === trip.trip_id
                    ? "Loading trip PIN..."
                    : pin?.tripId === trip.trip_id ? "Refresh trip PIN" : "Show trip PIN"}
                </Text>
              </Pressable>
            ) : null}
            {pin?.tripId === trip.trip_id ? (
              <View className="items-center rounded-xl bg-zugu-light p-4">
                <Text style={styles.pinLabel}>Share this PIN with your rider</Text>
                <Text selectable style={styles.pinValue}>{pin.value}</Text>
                <Text style={styles.meta}>Expires {new Date(pin.expiresAt).toLocaleTimeString()}</Text>
              </View>
            ) : null}
            {pinMutation.isError && pinMutation.variables === trip.trip_id ? (
              <Text style={styles.error}>{pinMutation.error.message}</Text>
            ) : null}
            {CANCELLABLE_STATUSES.has(trip.status) ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Cancel ride"
                onPress={() => {
                  setFormError(null);
                  setCancelReason("");
                  setCancelTarget(trip);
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
                  Cancel ride
                </Text>
              </Pressable>
            ) : null}
          </TripCard>
        ))}

        <View className="mt-2 gap-3">
          <View className="flex-row items-center justify-between">
            <Text style={styles.heading}>Ride history</Text>
            {historyQuery.isLoading ? <Text style={styles.meta}>Loading...</Text> : null}
          </View>
          <View className="flex-row gap-2">
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ selected: historyFilter === "COMPLETED" }}
              onPress={() => setHistoryFilter("COMPLETED")}
              style={[styles.filterChip, historyFilter === "COMPLETED" && styles.filterChipActive]}
            >
              <Text style={[styles.filterText, historyFilter === "COMPLETED" && styles.filterTextActive]}>Completed</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ selected: historyFilter === "CANCELLED" }}
              onPress={() => setHistoryFilter("CANCELLED")}
              style={[styles.filterChip, historyFilter === "CANCELLED" && styles.filterChipActive]}
            >
              <Text style={[styles.filterText, historyFilter === "CANCELLED" && styles.filterTextActive]}>Cancelled</Text>
            </Pressable>
          </View>
        </View>
        {historyQuery.isError ? (
          <ErrorState
            title="Could not load ride history"
            message={historyQuery.error instanceof Error ? historyQuery.error.message : "Try again."}
            onRetry={() => void historyQuery.refetch()}
          />
        ) : null}
        {!historyQuery.isLoading && !historyQuery.isError && historyTrips.length === 0 ? (
          <EmptyMessage text="Completed and past rides will appear here." />
        ) : null}
        {historyTrips.map((trip) => (
          <TripCard key={trip.trip_id} trip={trip}>
            {trip.status === "COMPLETED" && trip.rider_name && trip.rating_score === null ? (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Rate your rider"
                onPress={() => {
                  setRatingTarget(trip);
                  setRatingScore(5);
                  setRatingComment("");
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
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                  Rate your rider
                </Text>
              </Pressable>
            ) : trip.rating_score !== null ? (
              <Text style={styles.meta}>Your rating: {trip.rating_score}/5</Text>
            ) : null}
          </TripCard>
        ))}
      </ScrollView>

      <Modal
        visible={Boolean(cancelTarget)}
        transparent
        animationType="fade"
        onRequestClose={() => setCancelTarget(null)}
      >
        <View className="flex-1 justify-center bg-black/40 px-5">
          <View className="gap-4 rounded-2xl bg-white p-5">
            <Text style={styles.heading}>Cancel this ride?</Text>
            <Text style={styles.meta}>
              The backend requires a cancellation reason and will decide whether this ride can be cancelled.
            </Text>
            <TextInputField
              label="Reason"
              value={cancelReason}
              onChangeText={setCancelReason}
              placeholder="Tell us why you are cancelling"
              autoCapitalize="sentences"
            />
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
            {cancelMutation.isError ? (
              <Text style={styles.error}>{cancelMutation.error.message}</Text>
            ) : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Confirm cancellation"
              accessibilityState={{ disabled: cancelMutation.isPending, busy: cancelMutation.isPending }}
              disabled={cancelMutation.isPending}
              onPress={() => void submitCancellation()}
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
                opacity: cancelMutation.isPending ? 0.65 : pressed ? 0.88 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                {cancelMutation.isPending ? "Cancelling..." : "Confirm cancellation"}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              disabled={cancelMutation.isPending}
              onPress={() => setCancelTarget(null)}
              className="items-center py-2"
            >
              <Text style={styles.link}>Keep ride</Text>
            </Pressable>
          </View>
        </View>
      </Modal>

      <Modal
        visible={Boolean(ratingTarget)}
        transparent
        animationType="fade"
        onRequestClose={() => setRatingTarget(null)}
      >
        <View className="flex-1 justify-center bg-black/40 px-5">
          <View className="gap-4 rounded-2xl bg-white p-5">
            <Text style={styles.heading}>How was your ride?</Text>
            <Text style={styles.meta}>Rate {ratingTarget?.rider_name ?? "your rider"} to help keep ZUGU safe and reliable.</Text>
            <View className="flex-row justify-center gap-2">
              {[1, 2, 3, 4, 5].map((score) => (
                <Pressable
                  key={score}
                  accessibilityRole="button"
                  accessibilityLabel={`${score} stars`}
                  accessibilityState={{ selected: ratingScore === score }}
                  onPress={() => setRatingScore(score)}
                  style={{ padding: 5 }}
                >
                  <Text style={{ fontSize: 30, color: score <= ratingScore ? "#F5A623" : "#D5DADF" }}>★</Text>
                </Pressable>
              ))}
            </View>
            <TextInputField
              label="Comment (optional)"
              value={ratingComment}
              onChangeText={setRatingComment}
              placeholder="Share your feedback"
              autoCapitalize="sentences"
            />
            {ratingMutation.isError ? <Text style={styles.error}>{ratingMutation.error.message}</Text> : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Submit rating"
              accessibilityState={{ disabled: ratingMutation.isPending, busy: ratingMutation.isPending }}
              disabled={ratingMutation.isPending}
              onPress={() => {
                if (ratingTarget) ratingMutation.mutate({
                  tripId: ratingTarget.trip_id,
                  score: ratingScore,
                  comment: ratingComment.trim(),
                });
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
                opacity: ratingMutation.isPending ? 0.65 : pressed ? 0.88 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                {ratingMutation.isPending ? "Submitting rating..." : "Submit rating"}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              disabled={ratingMutation.isPending}
              onPress={() => setRatingTarget(null)}
              className="items-center py-2"
            >
              <Text style={styles.link}>Not now</Text>
            </Pressable>
          </View>
        </View>
      </Modal>
    </>
  );
}

function LoadingMessage({ text }: { text: string }) {
  return <Text style={styles.meta}>{text}</Text>;
}

function EmptyMessage({ text }: { text: string }) {
  return (
    <View className="items-center rounded-2xl bg-white px-5 py-7">
      <Text style={styles.meta}>{text}</Text>
    </View>
  );
}

const styles = {
  heading: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 17 },
  meta: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, lineHeight: 17 },
  pinLabel: { color: colors.green, fontFamily: typography.family.semiBold, fontSize: 12 },
  pinValue: { color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 30, letterSpacing: 7, marginVertical: 6 },
  error: { color: colors.red, fontFamily: typography.family.semiBold, fontSize: 12 },
  link: { color: colors.green, fontFamily: typography.family.bold, fontSize: 13 },
  filterChip: { borderRadius: 999, backgroundColor: "#EEF0F1", paddingHorizontal: 18, paddingVertical: 9 },
  filterChipActive: { backgroundColor: colors.green },
  filterText: { color: colors.muted, fontFamily: typography.family.bold, fontSize: 11 },
  filterTextActive: { color: colors.white },
};
