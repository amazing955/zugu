import { apiClient } from "./client";
import type { ApiEnvelope } from "../../types/auth";

export type TripStatus =
  | "REQUESTED"
  | "ACCEPTED"
  | "ARRIVED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "CANCELLED"
  | "EXPIRED";

export interface Trip {
  id: number;
  trip_id: string;
  passenger_id: string;
  passenger_name: string;
  rider_name: string | null;
  rider_zugu_id: string | null;
  motorcycle_registration: string | null;
  motorcycle_make: string | null;
  motorcycle_model: string | null;
  pickup_location: string;
  pickup_latitude: string;
  pickup_longitude: string;
  destination_location: string;
  destination_latitude: string;
  destination_longitude: string;
  status: TripStatus;
  estimated_distance_km: string | null;
  actual_distance_km: string | null;
  estimated_duration_minutes: number | null;
  actual_duration_minutes: number | null;
  estimated_fare: string;
  final_fare: string | null;
  currency: string;
  passenger_notes: string;
  ride_category: "BODA";
  payment_method: "CASH" | "MTN_MOMO" | "AIRTEL_MONEY";
  payment_status: "PENDING" | "PAID" | "FAILED" | "REFUNDED" | null;
  scheduled_for: string | null;
  promo_code: string;
  discount_amount: string;
  rider_phone: string | null;
  passenger_phone: string | null;
  rating_score: number | null;
  rider_rating_average: number | null;
  rider_rating_count: number;
  rider_pickup_distance_km: string | null;
  requested_at: string;
  accepted_at: string | null;
  arrived_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  cancellation_reason: string;
}

export interface TripRequest {
  pickup_location: string;
  pickup_latitude: number;
  pickup_longitude: number;
  destination_location: string;
  destination_latitude: number;
  destination_longitude: number;
  passenger_notes?: string;
  ride_category?: "BODA";
  payment_method?: "CASH";
  scheduled_for?: string | null;
  promo_code?: string;
}

export interface TripPin {
  verification_pin: string;
  expires_at: string;
}

export const tripQueryKeys = {
  passengerTrips: ["trips", "passenger", "all"] as const,
  passengerHistory: ["trips", "passenger", "history"] as const,
  riderTrips: ["trips", "rider", "all"] as const,
  riderHistory: ["trips", "rider", "history"] as const,
  riderAvailable: ["trips", "rider", "available"] as const,
};

export const ACTIVE_TRIP_STATUSES: TripStatus[] = [
  "REQUESTED",
  "ACCEPTED",
  "ARRIVED",
  "IN_PROGRESS",
];

export function isActiveTrip(status: TripStatus) {
  return ACTIVE_TRIP_STATUSES.includes(status);
}

export function tripStatusLabel(status: TripStatus) {
  const labels: Record<TripStatus, string> = {
    REQUESTED: "Finding a rider",
    ACCEPTED: "Rider assigned",
    ARRIVED: "Rider arrived",
    IN_PROGRESS: "In progress",
    COMPLETED: "Completed",
    CANCELLED: "Cancelled",
    EXPIRED: "Expired",
  };
  return labels[status];
}

export interface FareEstimateRequest {
  pickup_latitude: number;
  pickup_longitude: number;
  destination_latitude: number;
  destination_longitude: number;
}

export interface FareEstimate {
  calculated_fare: string;
  minimum_fare: string;
  maximum_fare: string;
  estimated_distance_km: string;
  currency: string;
}

export async function getFareEstimate(fields: FareEstimateRequest) {
  const response = await apiClient.post<ApiEnvelope<FareEstimate>>("/trips/fare/estimate/", fields);
  return response.data.data!;
}

export async function requestTrip(fields: TripRequest) {
  const response = await apiClient.post<ApiEnvelope<Trip>>("/trips/request/", fields);
  return response.data.data!;
}

export async function getPassengerTrips() {
  const response = await apiClient.get<Trip[]>("/trips/my-trips/");
  return response.data;
}

export async function getPassengerTripHistory() {
  const response = await apiClient.get<Trip[]>("/trips/passenger/history/");
  return response.data;
}

export async function cancelTrip(tripId: string, reason: string) {
  const response = await apiClient.post<ApiEnvelope<Trip>>(
    `/trips/${encodeURIComponent(tripId)}/cancel/`,
    { reason },
  );
  return response.data.data!;
}

export async function revealTripPin(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<TripPin>>(
    `/trips/${encodeURIComponent(tripId)}/reveal-pin/`,
  );
  return response.data.data!;
}

export async function getAvailableTrips() {
  const response = await apiClient.get<Trip[]>("/trips/rider/available/");
  return response.data;
}

export async function getRiderTrips() {
  const response = await apiClient.get<Trip[]>("/trips/rider/my-trips/");
  return response.data;
}

export async function getRiderTripHistory() {
  const response = await apiClient.get<Trip[]>("/trips/rider/history/");
  return response.data;
}

export async function acceptTrip(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<Trip>>(
    `/trips/${encodeURIComponent(tripId)}/accept/`,
  );
  return response.data.data!;
}

export async function markTripArrived(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<Trip>>(
    `/trips/${encodeURIComponent(tripId)}/arrived/`,
  );
  return response.data.data!;
}

export async function verifyTripPin(tripId: string, pin: string) {
  const response = await apiClient.post<ApiEnvelope<null>>(
    `/trips/${encodeURIComponent(tripId)}/verify-pin/`,
    { pin },
  );
  return response.data;
}

export async function startTrip(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<Trip>>(
    `/trips/${encodeURIComponent(tripId)}/start/`,
  );
  return response.data.data!;
}

export async function completeTrip(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<Trip>>(
    `/trips/${encodeURIComponent(tripId)}/complete/`,
  );
  return response.data.data!;
}


export async function rateTrip(tripId: string, score: number, comment = "") {
  const response = await apiClient.post<ApiEnvelope<{ score: number; comment: string }>>(
    `/trips/${encodeURIComponent(tripId)}/rate/`,
    { score, comment },
  );
  return response.data.data!;
}

export async function confirmCashPayment(tripId: string) {
  const response = await apiClient.post<ApiEnvelope<{ status: string; amount: string; currency: string }>>(
    `/trips/${encodeURIComponent(tripId)}/payment/confirm-cash/`,
  );
  return response.data.data!;
}

export async function validatePromoCode(code: string) {
  const response = await apiClient.post<ApiEnvelope<{
    code: string;
    discount_percent: number;
    discount_amount: string;
    max_discount: string | null;
    minimum_fare: string;
  }>>("/trips/promo/validate/", { code });
  return response.data.data!;
}


export interface RiderTripDashboard {
  total_assigned_trips: number;
  completed_trips: number;
  cancelled_trips: number;
  active_trips: number;
  available_trip_requests: number;
  total_distance_travelled: string;
  total_recorded_fare: string;
  today_recorded_fare: string;
  paid_trip_count: number;
  zugu_commission_rate: string;
  total_gross_fare: string;
  zugu_commission_total: string;
  rider_net_earnings: string;
  today_gross_fare: string;
  today_zugu_commission: string;
  today_rider_net_earnings: string;
}

export async function getRiderTripDashboard() {
  const response = await apiClient.get<ApiEnvelope<RiderTripDashboard>>("/trips/rider/dashboard/");
  return response.data.data!;
}


export async function declineTrip(tripId: string, reason = "") {
  const response = await apiClient.post<ApiEnvelope<{ trip_id: string }>>(
    `/trips/${encodeURIComponent(tripId)}/decline/`,
    { reason },
  );
  return response.data.data!;
}


export interface TripChatMessage {
  id: number;
  body: string;
  sender_id: number;
  sender_name: string;
  sender_role: 'PASSENGER' | 'RIDER' | 'ADMIN';
  created_at: string;
  read_at: string | null;
}

export interface TripChatResponse {
  messages: TripChatMessage[];
  can_send: boolean;
}

export async function getTripChat(tripId: string) {
  const response = await apiClient.get<TripChatResponse>(
    `/trips/${encodeURIComponent(tripId)}/chat/`,
  );
  return response.data;
}

export async function sendTripMessage(tripId: string, body: string) {
  const response = await apiClient.post<TripChatMessage>(
    `/trips/${encodeURIComponent(tripId)}/chat/`,
    { body },
  );
  return response.data;
}
