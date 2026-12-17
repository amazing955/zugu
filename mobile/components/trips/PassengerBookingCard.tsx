import { useEffect, useState } from "react";
import { Platform, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import * as Location from "expo-location";
import { router } from "expo-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorState } from "../common/ErrorState";
import { AppIcon } from "../common/Icon";
import { ApiError } from "../../services/api/client";
import {
  getPassengerTrips,
  getFareEstimate,
  isActiveTrip,
  requestTrip,
  tripQueryKeys,
  type Trip,
  type TripRequest,
} from "../../services/api/trips";
import { colors, radii, spacing, typography } from "../../theme/tokens";
import { TripCard } from "./TripCard";
import { TripLiveMap } from "./TripLiveMap";
import { TripMapPicker } from "./TripMapPicker";
import { useAuthStore } from "../../store/authStore";
import { getUnreadNotificationCount } from "../../services/api/notifications";
import type { MapPoint } from "./mapTypes";
import { reverseGeocodeOpenStreetMapPlace, searchOpenStreetMapPlace, searchOpenStreetMapPlaces, type PlaceResult } from "../../services/maps/openStreetMap";

interface PlaceFields {
  label: string;
  latitude: string;
  longitude: string;
}

function toMapPoint(place: PlaceFields): MapPoint | null {
  if (!place.latitude.trim() || !place.longitude.trim()) return null;
  const latitude = Number(place.latitude);
  const longitude = Number(place.longitude);
  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    latitude < -90 ||
    latitude > 90 ||
    longitude < -180 ||
    longitude > 180
  ) {
    return null;
  }
  return { latitude, longitude };
}

function coordinateText(value: number) {
  return value.toFixed(6);
}

export function PassengerBookingCard() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const unreadNotifications = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: getUnreadNotificationCount,
    refetchInterval: 30_000,
  });
  const [pickup, setPickup] = useState<PlaceFields>({ label: "", latitude: "", longitude: "" });
  const [destination, setDestination] = useState<PlaceFields>({ label: "", latitude: "", longitude: "" });
  const [target, setTarget] = useState<"pickup" | "destination">("pickup");
  const [locationError, setLocationError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [recentRequest, setRecentRequest] = useState<Trip | null>(null);
  const [locating, setLocating] = useState(false);
  const [resolvingPlaces, setResolvingPlaces] = useState(false);
  const [pickupSuggestions, setPickupSuggestions] = useState<PlaceResult[]>([]);
  const [destinationSuggestions, setDestinationSuggestions] = useState<PlaceResult[]>([]);
  const [searchingPickup, setSearchingPickup] = useState(false);
  const [searchingDestination, setSearchingDestination] = useState(false);

  useEffect(() => {
    const query = pickup.label.trim();
    if (query.length < 3 || toMapPoint(pickup)) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      setSearchingPickup(true);
      try {
        const results = await searchOpenStreetMapPlaces(query);
        if (!cancelled) setPickupSuggestions(results);
      } catch {
        if (!cancelled) setPickupSuggestions([]);
      } finally {
        if (!cancelled) setSearchingPickup(false);
      }
    }, 350);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [pickup]);

  useEffect(() => {
    const query = destination.label.trim();
    if (query.length < 3 || toMapPoint(destination)) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      setSearchingDestination(true);
      try {
        const results = await searchOpenStreetMapPlaces(query);
        if (!cancelled) setDestinationSuggestions(results);
      } catch {
        if (!cancelled) setDestinationSuggestions([]);
      } finally {
        if (!cancelled) setSearchingDestination(false);
      }
    }, 350);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [destination]);

  const tripsQuery = useQuery({
    queryKey: tripQueryKeys.passengerTrips,
    queryFn: getPassengerTrips,
    refetchInterval: (query) =>
      query.state.data?.some((trip) => isActiveTrip(trip.status)) ? 15_000 : false,
  });
  const activeTrip = tripsQuery.data?.find((trip) => isActiveTrip(trip.status)) ?? null;
  const selectedPickupPoint = toMapPoint(pickup);
  const selectedDestinationPoint = toMapPoint(destination);
  const fareEstimateQuery = useQuery({
    queryKey: [
      "trips",
      "fare-estimate",
      selectedPickupPoint?.latitude,
      selectedPickupPoint?.longitude,
      selectedDestinationPoint?.latitude,
      selectedDestinationPoint?.longitude,
    ],
    queryFn: () => {
      if (!selectedPickupPoint || !selectedDestinationPoint) {
        throw new Error("Choose both pickup and destination points.");
      }
      return getFareEstimate({
        pickup_latitude: selectedPickupPoint.latitude,
        pickup_longitude: selectedPickupPoint.longitude,
        destination_latitude: selectedDestinationPoint.latitude,
        destination_longitude: selectedDestinationPoint.longitude,
      });
    },
    enabled: Boolean(selectedPickupPoint && selectedDestinationPoint) && !activeTrip,
    staleTime: 30_000,
  });
  const latestRecentRequest = recentRequest
    ? tripsQuery.data?.find((trip) => trip.trip_id === recentRequest.trip_id) ?? recentRequest
    : null;
  const showRecentRequest = Boolean(latestRecentRequest && isActiveTrip(latestRecentRequest.status));

  // Once the server confirms that this request is no longer active, return the
  // booking screen to a clean state so the passenger can request another ride.
  useEffect(() => {
    if (!recentRequest || !tripsQuery.data) return;
    const updatedRequest = tripsQuery.data.find(
      (trip) => trip.trip_id === recentRequest.trip_id,
    );
    if (!updatedRequest || isActiveTrip(updatedRequest.status)) return;

    // This effect synchronizes the local booking form with the server's terminal trip status.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setRecentRequest(null);
    setPickup({ label: "", latitude: "", longitude: "" });
    setDestination({ label: "", latitude: "", longitude: "" });
    setPickupSuggestions([]);
    setDestinationSuggestions([]);
    setSearchingPickup(false);
    setSearchingDestination(false);
    setLocationError(null);
    setFormError(null);
    setTarget("pickup");
    void queryClient.invalidateQueries({ queryKey: ["trips", "fare-estimate"] });
  }, [recentRequest, tripsQuery.data, queryClient]);

  const passengerProfileMissing =
    tripsQuery.error instanceof ApiError &&
    tripsQuery.error.status === 404 &&
    tripsQuery.error.message.toLowerCase().includes("passenger profile");

  const booking = useMutation({
    mutationFn: requestTrip,
    onSuccess: async (trip) => {
      setRecentRequest(trip);
      setFormError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: tripQueryKeys.passengerTrips }),
        queryClient.invalidateQueries({ queryKey: tripQueryKeys.passengerHistory }),
      ]);
    },
  });

  async function locatePickup() {
    setLocationError(null);
    setLocating(true);
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== "granted") {
        setLocationError("Allow location access to use your current position as pickup.");
        return;
      }
      const current = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });
      const latitude = current.coords.latitude;
      const longitude = current.coords.longitude;
      const place = await reverseGeocodeOpenStreetMapPlace(latitude, longitude).catch(() => null);
      setPickup({
        label: place?.label ?? "Current location",
        latitude: coordinateText(latitude),
        longitude: coordinateText(longitude),
      });
      setPickupSuggestions([]);
      setTarget("pickup");
    } catch (error) {
      setLocationError(error instanceof Error ? error.message : "Could not read your current location.");
    } finally {
      setLocating(false);
    }
  }

  async function setMapPoint(point: MapPoint) {
    const fields = {
      latitude: coordinateText(point.latitude),
      longitude: coordinateText(point.longitude),
    };
    const place = await reverseGeocodeOpenStreetMapPlace(point.latitude, point.longitude).catch(() => null);
    if (target === "pickup") {
      setPickup((current) => ({
        ...current,
        ...fields,
        label: (place?.label ?? current.label) || "Selected pickup point",
      }));
      setPickupSuggestions([]);
      setSearchingPickup(false);
    } else {
      setDestination((current) => ({
        ...current,
        ...fields,
        label: (place?.label ?? current.label) || "Selected destination point",
      }));
      setDestinationSuggestions([]);
      setSearchingDestination(false);
    }
  }

  function selectSuggestion(which: "pickup" | "destination", place: PlaceResult) {
    const fields = {
      label: place.label,
      latitude: coordinateText(place.latitude),
      longitude: coordinateText(place.longitude),
    };
    if (which === "pickup") {
      setPickup(fields);
      setPickupSuggestions([]);
      setSearchingPickup(false);
      setTarget("pickup");
    } else {
      setDestination(fields);
      setDestinationSuggestions([]);
      setSearchingDestination(false);
      setTarget("destination");
    }
  }

  function updatePlace(
    which: "pickup" | "destination",
    field: keyof PlaceFields,
    value: string,
  ) {
    const update = (place: PlaceFields) => ({
      ...place,
      [field]: value,
      ...(field === "label" ? { latitude: "", longitude: "" } : {}),
    });
    if (which === "pickup") {
      setPickup(update);
      setPickupSuggestions([]);
      setSearchingPickup(false);
    } else {
      setDestination(update);
      setDestinationSuggestions([]);
      setSearchingDestination(false);
    }
  }

  async function submitBooking() {
    setFormError(null);
    setRecentRequest(null);
    if (!pickup.label.trim() || !destination.label.trim()) {
      setFormError("Enter both pickup and destination addresses.");
      return;
    }
    setResolvingPlaces(true);
    try {
      const pickupPoint = toMapPoint(pickup) ?? await searchOpenStreetMapPlace(pickup.label);
      const destinationPoint = toMapPoint(destination) ?? await searchOpenStreetMapPlace(destination.label);
      if (!pickupPoint || !destinationPoint) {
        setFormError("We could not find one of those places. Try a clearer address or select the point on the map.");
        return;
      }
      setPickup((current) => ({
        ...current,
        latitude: coordinateText(pickupPoint.latitude),
        longitude: coordinateText(pickupPoint.longitude),
      }));
      setDestination((current) => ({
        ...current,
        latitude: coordinateText(destinationPoint.latitude),
        longitude: coordinateText(destinationPoint.longitude),
      }));

      const scheduledFor: string | null = null;
      const request: TripRequest = {
        pickup_location: pickup.label.trim(),
        pickup_latitude: pickupPoint.latitude,
        pickup_longitude: pickupPoint.longitude,
        destination_location: destination.label.trim(),
        destination_latitude: destinationPoint.latitude,
        destination_longitude: destinationPoint.longitude,
        ride_category: "BODA",
        payment_method: "CASH",
        scheduled_for: scheduledFor,
      };
      booking.mutate(request);
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not find your pickup or destination.");
    } finally {
      setResolvingPlaces(false);
    }
  }

  const isBookingDisabled =
    booking.isPending ||
    resolvingPlaces ||
    tripsQuery.isLoading ||
    tripsQuery.isError ||
    Boolean(activeTrip) ||
    Boolean(recentRequest);

  return (
    <View style={{ flex: 1, backgroundColor: "#E8F1EB" }}>
      <TripMapPicker
        target={target}
        pickup={toMapPoint(pickup)}
        destination={toMapPoint(destination)}
        onSelect={setMapPoint}
      />
      <View pointerEvents="box-none" style={styles.mapHeader}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>{(user?.username || "Z").slice(0, 1).toUpperCase()}</Text>
        </View>
        <View className="flex-1">
          <Text style={styles.greeting}>Good morning 👋</Text>
          <Text numberOfLines={1} style={styles.userName}>{user?.username || "ZUGU passenger"}</Text>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open notifications"
          onPress={() => router.push("/(passenger)/notifications")}
          style={styles.headerAction}
        >
          <AppIcon name="bell" color={colors.green} size={21} />
          {unreadNotifications.data ? (
            <View style={styles.notificationBadge}>
              <Text style={styles.notificationBadgeText}>{unreadNotifications.data > 99 ? "99+" : unreadNotifications.data}</Text>
            </View>
          ) : null}
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open profile"
          onPress={() => router.push("/(passenger)/profile")}
          style={styles.headerAction}
        >
          <AppIcon name="profile" color={colors.green} size={21} />
        </Pressable>
      </View>

      <View style={styles.sheet}>
        <View style={styles.sheetHandle} />
        <View style={{ gap: 4, paddingTop: 2 }}>
          <View className="flex-row items-center justify-between">
            <Text style={styles.sheetTitle}>Where are you going?</Text>
            <View style={styles.securePill}>
              <AppIcon name="shield" color={colors.green} size={12} />
              <Text style={styles.securePillText}>Safe ride</Text>
            </View>
          </View>
          <Text style={styles.sheetSubtitle}>Choose your pickup and destination to request a rider.</Text>
        </View>
        <ScrollView
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
          style={{ flex: 1, minHeight: 0 }}
          contentContainerStyle={{ gap: 6, paddingBottom: spacing.sm }}
        >
          {tripsQuery.isLoading ? (
            <Text style={styles.subtleNotice}>Checking your rides...</Text>
          ) : null}

          {passengerProfileMissing ? (
            <View style={styles.profileNotice}>
              <View style={{ flex: 1 }}>
                <Text style={styles.noticeTitle}>Complete your passenger profile</Text>
                <Text style={styles.noticeText}>Set it up before requesting a ride.</Text>
              </View>
              <Pressable
                accessibilityRole="button"
                onPress={() => router.push("/(passenger)/profile")}
                style={styles.profileAction}
              >
                <Text style={styles.profileActionText}>Set up</Text>
              </Pressable>
            </View>
          ) : null}

          {tripsQuery.isError && !passengerProfileMissing ? (
            <ErrorState
              title="Rides are unavailable"
              message={tripsQuery.error instanceof Error
                ? tripsQuery.error.message
                : "Please try again in a moment."}
              onRetry={() => void tripsQuery.refetch()}
            />
          ) : null}

          {activeTrip ? (
            <View style={{ gap: spacing.sm }}>
              <Text style={styles.sectionTitle}>Your active ride</Text>
              <TripCard trip={activeTrip}>
                {activeTrip.status !== "REQUESTED" ? (
                  <TripLiveMap trip={activeTrip} mode="follow" />
                ) : null}
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="View ride details"
                  onPress={() => router.push("/(passenger)/trips")}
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
                    View ride details
                  </Text>
                </Pressable>
              </TripCard>
            </View>
          ) : null}

          {!activeTrip ? (
            <>
              <LocationInputRow
                label="Pick up"
                value={pickup.label}
                placeholder="Current location or address"
                selected={target === "pickup"}
                color={colors.blue}
                onChangeText={(value) => updatePlace("pickup", "label", value)}
                onSelect={() => setTarget("pickup")}
                actionLabel={locating ? "Wait" : "Locate"}
                actionAccessibilityLabel="Use current location for pickup"
                actionDisabled={locating}
                onAction={() => void locatePickup()}
                suggestions={pickupSuggestions}
                searching={searchingPickup}
                onSelectSuggestion={(place) => selectSuggestion("pickup", place)}
              />
              <LocationInputRow
                label="Where to"
                value={destination.label}
                placeholder="Type a destination"
                selected={target === "destination"}
                color={colors.orange}
                onChangeText={(value) => updatePlace("destination", "label", value)}
                onSelect={() => setTarget("destination")}
                actionLabel="Map"
                actionAccessibilityLabel="Choose destination on map"
                onAction={() => setTarget("destination")}
                suggestions={destinationSuggestions}
                searching={searchingDestination}
                onSelectSuggestion={(place) => selectSuggestion("destination", place)}
              />

              {selectedPickupPoint && selectedDestinationPoint ? (
                <View
                  accessibilityLiveRegion="polite"
                  style={{
                    borderRadius: 14,
                    paddingHorizontal: 13,
                    paddingVertical: 11,
                    backgroundColor: colors.greenLight,
                    borderWidth: 1,
                    borderColor: colors.green + "30",
                    gap: 3,
                  }}
                >
                  <Text style={{ color: colors.muted, fontFamily: typography.family.semiBold, fontSize: 10 }}>
                    ESTIMATED RIDE PRICE
                  </Text>
                  {fareEstimateQuery.isFetching ? (
                    <Text style={{ color: colors.green, fontFamily: typography.family.bold, fontSize: 14 }}>
                      Calculating fare...
                    </Text>
                  ) : fareEstimateQuery.data ? (
                    <Text style={{ color: colors.green, fontFamily: typography.family.extraBold, fontSize: 20 }}>
                      UGX {Number(fareEstimateQuery.data.minimum_fare).toLocaleString()} - {Number(fareEstimateQuery.data.maximum_fare).toLocaleString()}
                    </Text>
                  ) : (
                    <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 12 }}>
                      {fareEstimateQuery.isError ? "Could not calculate the fare. Please try again." : "Calculating your ride price..."}
                    </Text>
                  )}
                  <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 9 }}>
                    Estimated price range. Final fare may vary.
                  </Text>
                </View>
              ) : null}

              {locationError ? <Text style={styles.errorText}>{locationError}</Text> : null}
              {formError ? <Text style={styles.errorText}>{formError}</Text> : null}
              {booking.isError ? (
                <ErrorState title="Ride request failed" message={booking.error.message} />
              ) : null}

            </>
          ) : null}

          {showRecentRequest && latestRecentRequest && !activeTrip ? (
            <View style={styles.requestNotice}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.requestNoticeTitle}>Ride request sent</Text>
                <Text style={styles.requestNoticeText}>
                  {latestRecentRequest.trip_id} · {latestRecentRequest.status === "REQUESTED" ? "Finding a rider" : "Your ride is being arranged"}
                </Text>
              </View>
              <Pressable
                accessibilityRole="button"
                onPress={() => router.push("/(passenger)/trips")}
                style={styles.requestNoticeAction}
              >
                <Text style={styles.requestNoticeActionText}>Details</Text>
              </Pressable>
            </View>
          ) : null}
        </ScrollView>
        {!activeTrip ? (
          <View style={styles.requestRideFooter}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Request ride"
              accessibilityState={{ disabled: isBookingDisabled, busy: booking.isPending || resolvingPlaces }}
              disabled={isBookingDisabled}
              onPress={() => void submitBooking()}
              style={({ pressed }) => ({
                minHeight: 54,
                width: "100%",
                flexDirection: "row",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: radii.pill,
                backgroundColor: "#078447",
                borderWidth: 1,
                borderColor: "#078447",
                elevation: 4,
                opacity: pressed && !isBookingDisabled ? 0.9 : 1,
              })}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                {booking.isPending || resolvingPlaces ? "Finding locations..." : "Request ride"}
              </Text>
            </Pressable>
          </View>
        ) : null}
      </View>
    </View>
  );
}

function LocationInputRow({
  label,
  value,
  placeholder,
  selected,
  color,
  onChangeText,
  onSelect,
  actionLabel,
  actionAccessibilityLabel,
  actionDisabled = false,
  onAction,
  suggestions,
  searching,
  onSelectSuggestion,
}: {
  label: string;
  value: string;
  placeholder: string;
  selected: boolean;
  color: string;
  onChangeText: (value: string) => void;
  onSelect: () => void;
  actionLabel: string;
  actionAccessibilityLabel: string;
  actionDisabled?: boolean;
  onAction: () => void;
  suggestions: PlaceResult[];
  searching: boolean;
  onSelectSuggestion: (place: PlaceResult) => void;
}) {
  return (
    <View style={{ zIndex: suggestions.length || searching ? 40 : 1, gap: 0 }}>
      <View
        style={{
          flexDirection: "row",
          alignItems: "center",
          borderWidth: selected ? 1.5 : 1,
          borderColor: selected ? color : "#E9EEF4",
          borderRadius: suggestions.length || searching ? 16 : 17,
          borderBottomLeftRadius: suggestions.length || searching ? 0 : 17,
          borderBottomRightRadius: suggestions.length || searching ? 0 : 17,
          backgroundColor: colors.white,
          paddingHorizontal: spacing.md,
          minHeight: 62,
        }}
      >
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Select ${label.toLowerCase()} on map`}
        onPress={onSelect}
        style={{
          width: 34,
          height: 34,
          alignItems: "center",
          justifyContent: "center",
          borderRadius: radii.pill,
          backgroundColor: selected ? `${color}18` : colors.background,
        }}
      >
        <AppIcon name="pin" color={color} size={17} />
      </Pressable>
      <View style={{ flex: 1, marginLeft: spacing.md }}>
        <Text style={[styles.locationLabel, { color }]}>{label}</Text>
        <TextInput
          accessibilityLabel={`${label} location`}
          value={value}
          onChangeText={onChangeText}
          onFocus={onSelect}
          placeholder={placeholder}
          placeholderTextColor={colors.muted}
          autoCapitalize="words"
          autoCorrect={false}
          returnKeyType="done"
          style={styles.locationInput}
        />
      </View>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={actionAccessibilityLabel}
        accessibilityState={{ disabled: actionDisabled }}
        disabled={actionDisabled}
        onPress={onAction}
        style={styles.locationAction}
      >
        <Text style={[styles.locationActionText, { color }]}>{actionLabel}</Text>
      </Pressable>
      </View>
      {(searching || suggestions.length > 0) ? (
        <View style={styles.suggestionList}>
          {searching ? (
            <Text style={styles.suggestionHint}>Finding matching places…</Text>
          ) : null}
          {suggestions.map((place) => (
            <Pressable
              key={`${place.latitude}:${place.longitude}:${place.label}`}
              accessibilityRole="button"
              accessibilityLabel={`Choose ${place.label}`}
              onPress={() => onSelectSuggestion(place)}
              style={styles.suggestionItem}
            >
              <View style={styles.suggestionPin}>
                <AppIcon name="pin" color={colors.green} size={16} />
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text numberOfLines={2} style={styles.suggestionText}>{place.label}</Text>
                <Text style={styles.suggestionSubtext}>Tap to use this location</Text>
              </View>
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const styles = {
  mapHeader: {
    position: "absolute" as const,
    top: 12,
    left: 16,
    right: 16,
    zIndex: 5,
    flexDirection: "row" as const,
    alignItems: "center" as const,
    gap: 9,
  },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: colors.green,
    alignItems: "center" as const,
    justifyContent: "center" as const,
    borderWidth: 2,
    borderColor: colors.white,
  },
  avatarText: { color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 },
  greeting: { color: colors.text, fontFamily: typography.family.medium, fontSize: 10 },
  userName: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 13 },
  headerAction: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: colors.white,
    alignItems: "center" as const,
    justifyContent: "center" as const,
    borderWidth: 1,
    borderColor: colors.border,
  },
  notificationBadge: {
    position: "absolute" as const,
    top: -3,
    right: -3,
    minWidth: 17,
    height: 17,
    paddingHorizontal: 4,
    borderRadius: 9,
    backgroundColor: colors.red,
    alignItems: "center" as const,
    justifyContent: "center" as const,
    borderWidth: 1,
    borderColor: colors.white,
  },
  notificationBadgeText: { color: colors.white, fontFamily: typography.family.extraBold, fontSize: 8 },
  sheet: {
    position: "absolute" as const,
    left: 0,
    right: 0,
    bottom: 0,
    height: Platform.OS === "web" ? "60%" as const : "64%" as const,
    maxHeight: Platform.OS === "web" ? "60%" as const : "64%" as const,
    borderTopLeftRadius: 30,
    borderTopRightRadius: 30,
    backgroundColor: colors.white,
    paddingTop: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingBottom: 72,
    gap: spacing.sm,
    borderTopWidth: 1,
    borderColor: "#E9EEF5",
    shadowColor: colors.ink,
    shadowOffset: { width: 0, height: -6 },
    shadowOpacity: 0.10,
    shadowRadius: 20,
    elevation: 10,
  },
  requestRideFooter: {
    position: "absolute" as const,
    left: spacing.md,
    right: spacing.md,
    bottom: spacing.sm,
    zIndex: 100,
    elevation: 20,
    backgroundColor: colors.white,
    paddingTop: spacing.xs,
  },
  sheetTitle: { color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 17, letterSpacing: -0.3 },
  sheetSubtitle: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 14 },
  securePill: { flexDirection: "row" as const, alignItems: "center" as const, gap: 5, borderRadius: radii.pill, backgroundColor: colors.greenLight, paddingHorizontal: 9, paddingVertical: 6 },
  securePillText: { color: colors.green, fontFamily: typography.family.extraBold, fontSize: 9 },
  sheetHandle: {
    width: 38,
    height: 4,
    alignSelf: "center" as const,
    borderRadius: radii.pill,
    backgroundColor: colors.border,
  },
  profileNotice: {
    flexDirection: "row" as const,
    alignItems: "center" as const,
    gap: spacing.md,
    borderRadius: radii.md,
    backgroundColor: colors.greenLight,
    padding: spacing.md,
  },
  noticeTitle: { color: colors.text, fontFamily: typography.family.bold, fontSize: 13 },
  noticeText: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 2 },
  profileAction: {
    borderRadius: radii.pill,
    backgroundColor: colors.green,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
  },
  profileActionText: { color: colors.white, fontFamily: typography.family.bold, fontSize: 11 },
  requestNotice: {
    minHeight: 52,
    flexDirection: "row" as const,
    alignItems: "center" as const,
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.md,
    backgroundColor: colors.greenLight,
    borderWidth: 1,
    borderColor: "#CFE7D6",
  },
  requestNoticeTitle: { color: colors.green, fontFamily: typography.family.extraBold, fontSize: 12 },
  requestNoticeText: { color: colors.text, fontFamily: typography.family.medium, fontSize: 10 },
  requestNoticeAction: { borderRadius: radii.pill, backgroundColor: colors.green, paddingHorizontal: 13, paddingVertical: 8 },
  requestNoticeActionText: { color: colors.white, fontFamily: typography.family.extraBold, fontSize: 10 },
  subtleNotice: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 11 },
  sectionTitle: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 18 },
  paymentChoice: { flexDirection: "row" as const, alignItems: "center" as const, gap: spacing.md, borderRadius: 15, borderWidth: 1, borderColor: colors.greenLight, backgroundColor: "#F6FBF7", paddingHorizontal: spacing.md, paddingVertical: 7 },
  paymentTitle: { color: colors.text, fontFamily: typography.family.bold, fontSize: 11 },
  paymentSubtitle: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 9, marginTop: 2 },
  locationLabel: { fontFamily: typography.family.extraBold, fontSize: 9, letterSpacing: 0.6 },
  locationInput: {
    height: 25,
    padding: 0,
    color: colors.text,
    fontFamily: typography.family.semiBold,
    fontSize: 13,
  },
  locationAction: {
    borderRadius: radii.sm,
    backgroundColor: "transparent",
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
  },
  locationActionText: { color: colors.green, fontFamily: typography.family.bold, fontSize: 10 },
  suggestionList: {
    backgroundColor: colors.white,
    borderWidth: 1,
    borderTopWidth: 0,
    borderColor: "#DCE5E0",
    borderBottomLeftRadius: 16,
    borderBottomRightRadius: 16,
    overflow: "hidden" as const,
    elevation: 10,
    shadowColor: colors.ink,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.12,
    shadowRadius: 10,
  },
  suggestionItem: {
    flexDirection: "row" as const,
    alignItems: "center" as const,
    gap: spacing.sm,
    minHeight: 62,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: "#EDF1EE",
    backgroundColor: colors.white,
  },
  suggestionPin: { width: 30, height: 30, borderRadius: 15, backgroundColor: colors.greenLight, alignItems: "center" as const, justifyContent: "center" as const },
  suggestionText: { color: colors.ink, fontFamily: typography.family.semiBold, fontSize: 12, lineHeight: 17 },
  suggestionSubtext: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 },
  suggestionHint: { color: colors.green, fontFamily: typography.family.semiBold, fontSize: 12, paddingHorizontal: spacing.md, paddingVertical: spacing.md, backgroundColor: "#F5FAF6" },
  errorText: { color: colors.red, fontFamily: typography.family.semiBold, fontSize: 12, marginTop: 4 },
};
