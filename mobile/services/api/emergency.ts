import { apiClient } from "./client";
import type { ApiEnvelope } from "../../types/auth";

export interface EmergencyAlert {
  id: number;
  emergency_reference: string;
  trip_id: string | null;
  category: string;
  description: string;
  latitude: string | null;
  longitude: string | null;
  status: string;
  priority: string;
  triggered_at: string;
}

export async function triggerEmergency(input: {
  trip_id?: string;
  category?: "ACCIDENT" | "MEDICAL" | "THREAT" | "HARASSMENT" | "OTHER";
  description?: string;
  latitude?: number;
  longitude?: number;
  location_accuracy?: number | null;
  recorded_at?: string;
}) {
  const response = await apiClient.post<ApiEnvelope<EmergencyAlert>>(
    "/emergency/trigger/",
    input,
  );
  return response.data.data!;
}

export async function getMyEmergencyAlerts() {
  const response = await apiClient.get<ApiEnvelope<EmergencyAlert[]>>("/emergency/my-alerts/");
  return response.data.data ?? [];
}
