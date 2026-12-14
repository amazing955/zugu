import type { ReactNode } from "react";
import { Text, View } from "react-native";
import { AppCard } from "../cards/AppCard";
import { StatusBadge } from "../common/StatusBadge";
import { tripStatusLabel, type Trip, type TripStatus } from "../../services/api/trips";
import { colors, spacing, typography } from "../../theme/tokens";

const STATUS_TONES: Record<TripStatus, "blue" | "green" | "orange" | "red" | "neutral"> = {
  REQUESTED: "orange",
  ACCEPTED: "blue",
  ARRIVED: "green",
  IN_PROGRESS: "blue",
  COMPLETED: "green",
  CANCELLED: "red",
  EXPIRED: "neutral",
};

function displayFare(trip: Trip) {
  const fare = trip.status === "COMPLETED" && trip.final_fare ? trip.final_fare : trip.estimated_fare;
  return `${trip.currency} ${fare}`;
}

export function TripCard({
  trip,
  children,
  showPassenger = false,
}: {
  trip: Trip;
  children?: ReactNode;
  showPassenger?: boolean;
}) {
  return (
    <AppCard>
      <View className="flex-row items-start justify-between gap-3">
        <View className="flex-1">
          <Text style={styles.title}>{trip.trip_id}</Text>
          <Text style={styles.meta}>{new Date(trip.requested_at).toLocaleString()}</Text>
        </View>
        <StatusBadge label={tripStatusLabel(trip.status)} tone={STATUS_TONES[trip.status]} />
      </View>

      <View className="mt-4 gap-3">
        {showPassenger ? (
          <View>
            <Text style={styles.meta}>PASSENGER</Text>
            <Text style={styles.value}>{trip.passenger_name}</Text>
          </View>
        ) : null}
        {showPassenger && trip.rider_pickup_distance_km ? (
          <Text style={styles.meta}>You are {Number(trip.rider_pickup_distance_km).toFixed(1)} km from pickup</Text>
        ) : null}
        <LocationRow label="PICKUP" value={trip.pickup_location} />
        <LocationRow label="DESTINATION" value={trip.destination_location} />
      </View>

      <View className="mt-4 flex-row items-center justify-between border-t border-zugu-border pt-3">
        <Text style={styles.meta}>
          {trip.estimated_distance_km ? `${trip.estimated_distance_km} km · about ${trip.estimated_duration_minutes} min` : "Distance unavailable"}
        </Text>
        <Text style={styles.fare}>{displayFare(trip)}</Text>
      </View>
      {trip.scheduled_for ? (
        <Text style={styles.meta}>Scheduled pickup: {new Date(trip.scheduled_for).toLocaleString()}</Text>
      ) : null}
      <Text style={styles.meta}>
        Cash payment · {trip.payment_status === "PAID" ? "Paid" : trip.status === "COMPLETED" ? "Awaiting cash confirmation" : "Pay at destination"}
      </Text>

      {trip.rider_name ? (
        <View className="mt-3 rounded-xl bg-zugu-background p-3">
          <Text style={styles.meta}>ASSIGNED RIDER</Text>
          <Text style={styles.value}>{trip.rider_name}</Text>
          {trip.rider_rating_average !== null && trip.rider_rating_average !== undefined ? (
            <Text style={styles.rating}>★ {trip.rider_rating_average.toFixed(1)} · {trip.rider_rating_count} ride ratings</Text>
          ) : (
            <Text style={styles.meta}>New rider</Text>
          )}
          {trip.rider_phone ? <Text style={styles.meta}>Phone: {trip.rider_phone}</Text> : null}
          {trip.motorcycle_registration ? (
            <Text style={styles.meta}>
              {[trip.motorcycle_make, trip.motorcycle_model, trip.motorcycle_registration]
                .filter(Boolean)
                .join(" · ")}
            </Text>
          ) : null}
        </View>
      ) : null}

      {trip.passenger_notes ? (
        <Text className="mt-3" style={styles.meta}>Note: {trip.passenger_notes}</Text>
      ) : null}
      {children ? <View style={{ gap: spacing.sm, marginTop: spacing.md }}>{children}</View> : null}
    </AppCard>
  );
}

function LocationRow({ label, value }: { label: string; value: string }) {
  return (
    <View className="flex-row gap-3">
      <View
        className="mt-1 h-2.5 w-2.5 rounded-full"
        style={{ backgroundColor: label === "PICKUP" ? colors.blue : colors.orange }}
      />
      <View className="flex-1">
        <Text style={styles.meta}>{label}</Text>
        <Text style={styles.value}>{value}</Text>
      </View>
    </View>
  );
}

const styles = {
  title: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 14 },
  value: { color: colors.text, fontFamily: typography.family.semiBold, fontSize: 13, lineHeight: 19 },
  meta: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 16 },
  fare: { color: colors.green, fontFamily: typography.family.extraBold, fontSize: 14 },
  rating: { color: "#C18417", fontFamily: typography.family.bold, fontSize: 11, marginTop: 2 },
};
