export type UserRole = "PASSENGER" | "RIDER" | "ADMIN";
export type MobileUserRole = Exclude<UserRole, "ADMIN">;

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  phone_number: string | null;
  profile_photo?: string | null;
  role: UserRole;
  is_verified: boolean;
  created_at?: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: AuthUser;
}

export interface RegistrationPayload {
  username: string;
  email: string;
  phone_number: string;
  password: string;
  password2: string;
  verification_code: string;
  role: MobileUserRole;
}

export interface ApiEnvelope<T> {
  success: boolean;
  message: string;
  data?: T;
}

export interface CurrentUserResponse {
  success: boolean;
  message: string;
  user: AuthUser;
}
