import { apiClient } from "./client";
import type { ApiEnvelope } from "../../types/auth";
import { createUploadForm, type UploadFile } from "./uploads";

export type RiderStatus = "PENDING" | "UNDER_REVIEW" | "VERIFIED" | "REJECTED" | "SUSPENDED";
export type RiderAccountStatus = "ACTIVE" | "SUSPENDED" | "DEACTIVATED";
export type OwnershipType = "OWNED" | "LEASED" | "BORROWED";
export type RiderDocumentType =
  | "NATIONAL_ID"
  | "DRIVING_PERMIT"
  | "MOTORCYCLE_LOGBOOK"
  | "INSURANCE"
  | "OTHER";

export interface Motorcycle {
  id: number;
  registration_number: string;
  make: string;
  model: string;
  color: string;
  year: number | null;
  ownership_type: OwnershipType;
  is_primary: boolean;
  is_verified: boolean;
  photo?: string | null;
  created_at?: string;
}

export interface RiderDocument {
  id: number;
  document_type: RiderDocumentType;
  document_number: string;
  document_file: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  rejection_reason: string;
  uploaded_at: string;
  reviewed_at: string | null;
}

export interface RiderProfile {
  id: number;
  username: string;
  phone_number: string | null;
  national_id: string;
  date_of_birth: string | null;
  address: string;
  district: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  status: RiderStatus;
  account_status: RiderAccountStatus;
  is_online: boolean;
  zugu_id: string | null;
  registration_date: string;
  motorcycle: Motorcycle[];
  documents: RiderDocument[];
}

export interface RiderProfileFields {
  date_of_birth: string;
  address: string;
  district: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
}

export interface MotorcycleFields {
  registration_number: string;
  make: string;
  model: string;
  color: string;
  year?: number;
  ownership_type: OwnershipType;
  is_primary: boolean;
}

export interface RiderVerification {
  status: RiderStatus;
  account_status: RiderAccountStatus;
  history: Array<{
    decision: string;
    comments: string;
    verified_by__username: string | null;
    verified_at: string;
  }>;
}

export async function getRiderProfile() {
  const response = await apiClient.get<RiderProfile>("/riders/me/");
  return response.data;
}

export async function registerRiderProfile(
  fields: {
    national_id: string;
    date_of_birth: string;
    address: string;
    district: string;
    emergency_contact_name: string;
    emergency_contact_phone: string;
    motorcycle: Omit<MotorcycleFields, "year"> & { year?: number };
  },
) {
  const response = await apiClient.post<ApiEnvelope<unknown>>("/riders/register/", fields);
  return response.data;
}

export async function updateRiderProfile(fields: Partial<RiderProfileFields>) {
  await apiClient.patch("/riders/me/update/", fields);
}

export async function getRiderVerification() {
  const response = await apiClient.get<ApiEnvelope<RiderVerification>>(
    "/riders/verification/status/",
  );
  return response.data.data!;
}

export async function submitRiderVerification() {
  const response = await apiClient.post<ApiEnvelope<{ status: RiderStatus }>>(
    "/riders/verification/submit/",
  );
  return response.data.data;
}

export async function getRiderMotorcycles() {
  const response = await apiClient.get<Motorcycle[]>("/riders/motorcycles/");
  return response.data;
}

export async function createRiderMotorcycle(fields: MotorcycleFields, photo?: UploadFile) {
  if (!photo) {
    const response = await apiClient.post<ApiEnvelope<Motorcycle>>(
      "/riders/motorcycles/",
      fields,
    );
    return response.data.data!;
  }
  const form = await createUploadForm(
    Object.fromEntries(
      Object.entries(fields)
        .filter(([, value]) => value !== undefined)
        .map(([key, value]) => [key, String(value)]),
    ),
    "photo",
    photo,
  );
  const response = await apiClient.post<ApiEnvelope<Motorcycle>>(
    "/riders/motorcycles/",
    form,
    { headers: { "Content-Type": "multipart/form-data" } },
  );
  return response.data.data!;
}

export async function updateRiderMotorcycle(id: number, fields: Partial<MotorcycleFields>) {
  await apiClient.patch(`/riders/motorcycles/${id}/`, fields);
}

export async function setPrimaryRiderMotorcycle(id: number) {
  const response = await apiClient.patch<ApiEnvelope<Motorcycle>>(
    `/riders/motorcycles/${id}/primary/`,
  );
  return response.data.data;
}

export async function deleteRiderMotorcycle(id: number) {
  await apiClient.delete(`/riders/motorcycles/${id}/`);
}

export async function getRiderDocuments() {
  const response = await apiClient.get<RiderDocument[]>("/riders/documents/");
  return response.data;
}

export async function uploadRiderDocument(
  document_type: RiderDocumentType,
  document_number: string,
  file: UploadFile,
) {
  const form = await createUploadForm(
    { document_type, document_number },
    "document_file",
    file,
  );
  const response = await apiClient.post<ApiEnvelope<RiderDocument>>(
    "/riders/documents/",
    form,
    { headers: { "Content-Type": "multipart/form-data" } },
  );
  return response.data.data!;
}


export async function setRiderAvailability(is_online: boolean) {
  const response = await apiClient.patch<ApiEnvelope<{ is_online: boolean }>>(
    "/riders/availability/",
    { is_online },
  );
  return response.data.data!;
}

export async function updateRiderLocation(latitude: number, longitude: number) {
  await apiClient.post("/riders/location/", { latitude, longitude });
}
