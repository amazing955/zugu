import type {
  AuthUser,
  PasswordChangePayload,
  ProfileUpdatePayload,
  RegistrationPayload,
  VerifiedRegistrationPayload,
} from "../../types/auth";
import { apiRequest } from "./client";

type LoginResponse = {
  access: string;
  refresh: string;
  user: AuthUser;
};

type UserResponse = {
  user: AuthUser;
};

export function registerAccount(payload: VerifiedRegistrationPayload) {
  return apiRequest<AuthUser>("register/", { method: "POST", json: payload });
}

export function requestPhoneVerification(phone_number: string) {
  return apiRequest<{ success: boolean; message: string }>("phone-verification/request/", {
    method: "POST",
    json: { phone_number },
  });
}

export function loginAccount(username: string, password: string) {
  return apiRequest<LoginResponse>("login/", {
    method: "POST",
    json: { username, password },
  });
}

export async function getCurrentUser() {
  const response = await apiRequest<UserResponse>("me/");
  return response.user;
}

export async function updateCurrentUser(payload: ProfileUpdatePayload) {
  let response: UserResponse;

  if (payload.profile_photo) {
    const formData = new FormData();
    formData.set("email", payload.email);
    formData.set("phone_number", payload.phone_number);
    formData.set("profile_photo", payload.profile_photo);
    response = await apiRequest<UserResponse>("profile/update/", {
      method: "PATCH",
      body: formData,
    });
  } else {
    response = await apiRequest<UserResponse>("profile/update/", {
      method: "PATCH",
      json: {
        email: payload.email,
        phone_number: payload.phone_number,
      },
    });
  }

  return response.user;
}

export function changeAccountPassword(payload: PasswordChangePayload) {
  return apiRequest<{ success: boolean; message: string }>("change-password/", {
    method: "POST",
    json: payload,
  });
}

export function logoutAccount(refresh: string) {
  return apiRequest<{ success: boolean; message: string }>("logout/", {
    method: "POST",
    json: { refresh },
  });
}
