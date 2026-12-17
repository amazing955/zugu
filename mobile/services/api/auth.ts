import { apiClient, publicAuthConfig } from "./client";
import type {
  ApiEnvelope,
  AuthUser,
  CurrentUserResponse,
  LoginResponse,
  RegistrationPayload,
} from "../../types/auth";
import { createUploadForm, type UploadFile } from "./uploads";
import { Platform } from "react-native";


export interface GoogleAuthResponse {
  success: boolean;
  requires_phone_verification?: boolean;
  message?: string;
  email?: string;
  detail?: string;
  access?: string;
  refresh?: string;
  user?: AuthUser;
}

export async function authenticateWithGoogle(
  id_token: string,
  phone_number?: string,
  verification_code?: string,
) {
  const response = await apiClient.post<GoogleAuthResponse>(
    "/accounts/google/",
    { id_token, phone_number, verification_code },
    publicAuthConfig(),
  );
  return response.data;
}

export interface LoginCredentials {
  username: string;
  password: string;
}

export interface PhoneVerificationRequest {
  phone_number: string;
}

export interface RegistrationDetails {
  username: string;
  email: string;
  phone_number: string;
  password: string;
  password2: string;
  role: Exclude<AuthUser["role"], "ADMIN">;
}

export interface RiderApplicationRegistrationPayload extends RegistrationDetails {
  verification_code: string;
  national_id: string;
  date_of_birth: string;
  address: string;
  district: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  registration_number: string;
  make: string;
  model: string;
  color: string;
  ownership_type: "OWNED" | "LEASED" | "BORROWED";
  motorcycle_photo: UploadFile;
  national_id_document: UploadFile;
  driving_permit_document: UploadFile;
  motorcycle_logbook_document: UploadFile;
  driving_permit_number?: string;
  logbook_number?: string;
}

export async function registerRiderApplication(payload: RiderApplicationRegistrationPayload) {
  const form = new FormData();
  const { motorcycle_photo, national_id_document, driving_permit_document, motorcycle_logbook_document, ...fields } = payload;
  Object.entries(fields).forEach(([key, value]) => form.append(key, String(value ?? "")));
  const appendFile = async (field: string, file: UploadFile) => {
    if (Platform.OS === "web") {
      const blob = file.webFile ?? await (await fetch(file.uri)).blob();
      form.append(field, blob, file.name);
    } else {
      form.append(field, { uri: file.uri, name: file.name, type: file.type } as unknown as Blob);
    }
  };
  await Promise.all([
    appendFile("motorcycle_photo", motorcycle_photo),
    appendFile("national_id_document", national_id_document),
    appendFile("driving_permit_document", driving_permit_document),
    appendFile("motorcycle_logbook_document", motorcycle_logbook_document),
  ]);
  const response = await apiClient.post("/riders/register-application/", form, {
    ...publicAuthConfig(),
    // Remove the client's default application/json header so Axios can
    // generate the multipart boundary required for uploaded rider documents.
    headers: { "Content-Type": undefined },
  });
  return response.data;
}

export interface ProfileUpdatePayload {
  email?: string;
  phone_number?: string;
  profile_photo?: UploadFile;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_password: string;
}

export async function login(credentials: LoginCredentials) {
  const response = await apiClient.post<LoginResponse>(
    "/accounts/login/",
    credentials,
    publicAuthConfig(),
  );
  return response.data;
}

export async function requestPhoneVerification(phone_number: string) {
  const response = await apiClient.post<ApiEnvelope<undefined>>(
    "/accounts/phone-verification/request/",
    { phone_number } satisfies PhoneVerificationRequest,
    publicAuthConfig(),
  );
  return response.data;
}

export async function register(payload: RegistrationPayload) {
  const response = await apiClient.post<AuthUser>("/accounts/register/", payload, publicAuthConfig());
  return response.data;
}

export async function getCurrentUser() {
  const response = await apiClient.get<CurrentUserResponse>("/accounts/me/");
  return response.data.user;
}

export async function updateCurrentUser(payload: ProfileUpdatePayload) {
  const { profile_photo, ...fields } = payload;
  const data = profile_photo
    ? await createUploadForm(
        Object.fromEntries(
          Object.entries(fields).filter((entry): entry is [string, string] => typeof entry[1] === "string"),
        ),
        "profile_photo",
        profile_photo,
      )
    : fields;
  const response = await apiClient.patch<CurrentUserResponse>(
    "/accounts/profile/update/",
    data,
    profile_photo ? { headers: { "Content-Type": "multipart/form-data" } } : undefined,
  );
  return response.data.user;
}

export async function changePassword(payload: ChangePasswordPayload) {
  const response = await apiClient.post<ApiEnvelope<undefined>>(
    "/accounts/change-password/",
    payload,
  );
  return response.data;
}

export async function logout(refresh: string) {
  const response = await apiClient.post<ApiEnvelope<undefined>>(
    "/accounts/logout/",
    { refresh },
    publicAuthConfig(),
  );
  return response.data;
}
