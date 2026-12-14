import { apiClient } from "./client";
import type { ApiEnvelope } from "../../types/auth";

export interface PassengerProfile {
  id: number;
  passenger_id: string;
  full_name: string;
  profile_photo: string | null;
  date_of_birth: string | null;
  gender: "MALE" | "FEMALE" | "OTHER" | "PREFER_NOT_TO_SAY" | "";
  address: string;
  district: string;
  sub_county: string;
  bio: string;
  profile_completed: boolean;
  account_status: "ACTIVE" | "SUSPENDED" | "RESTRICTED";
  created_at: string;
  updated_at: string;
}

export type PassengerProfileFields = Pick<
  PassengerProfile,
  "date_of_birth" | "gender" | "address" | "district" | "sub_county" | "bio"
>;

export interface PassengerEmergencyContact {
  id: number;
  full_name: string;
  relationship: string;
  phone_number: string;
  email: string;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export type PassengerEmergencyContactFields = Pick<
  PassengerEmergencyContact,
  "full_name" | "relationship" | "phone_number" | "email" | "is_primary"
>;

export interface PassengerVerification {
  status: "PENDING" | "UNDER_REVIEW" | "VERIFIED" | "REJECTED";
  history: Array<{
    status: string;
    submitted_at: string;
    reviewed_at: string | null;
    review_comments: string;
    rejection_reason: string;
    reviewed_by__username: string | null;
  }>;
}

export interface PassengerAccountStatus {
  account_status: PassengerProfile["account_status"];
  history: Array<{
    action: string;
    reason: string;
    performed_by__username: string | null;
    created_at: string;
  }>;
}

export async function getPassengerProfile() {
  const response = await apiClient.get<PassengerProfile>("/passengers/me/");
  return response.data;
}

export async function createPassengerProfile(fields: PassengerProfileFields) {
  const response = await apiClient.post<ApiEnvelope<PassengerProfile>>(
    "/passengers/profile/create/",
    fields,
  );
  return response.data.data!;
}

export async function updatePassengerProfile(fields: Partial<PassengerProfileFields>) {
  const response = await apiClient.patch<PassengerProfile>(
    "/passengers/me/update/",
    fields,
  );
  return response.data;
}

export async function getPassengerVerification() {
  const response = await apiClient.get<ApiEnvelope<PassengerVerification>>(
    "/passengers/verification/status/",
  );
  return response.data.data!;
}

export async function getPassengerAccountStatus() {
  const response = await apiClient.get<ApiEnvelope<PassengerAccountStatus>>(
    "/passengers/account/status/",
  );
  return response.data.data!;
}

export async function getPassengerContacts() {
  const response = await apiClient.get<PassengerEmergencyContact[]>(
    "/passengers/emergency-contacts/",
  );
  return response.data;
}

export async function createPassengerContact(fields: PassengerEmergencyContactFields) {
  const response = await apiClient.post<ApiEnvelope<PassengerEmergencyContact>>(
    "/passengers/emergency-contacts/",
    fields,
  );
  return response.data.data!;
}

export async function updatePassengerContact(
  id: number,
  fields: Partial<PassengerEmergencyContactFields>,
) {
  const response = await apiClient.patch<PassengerEmergencyContact>(
    `/passengers/emergency-contacts/${id}/`,
    fields,
  );
  return response.data;
}

export async function deletePassengerContact(id: number) {
  await apiClient.delete(`/passengers/emergency-contacts/${id}/`);
}

export async function setPrimaryPassengerContact(id: number) {
  const response = await apiClient.post<ApiEnvelope<PassengerEmergencyContact>>(
    `/passengers/emergency-contacts/${id}/set-primary/`,
  );
  return response.data.data!;
}
