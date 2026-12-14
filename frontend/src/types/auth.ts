export type AccountRole = "PASSENGER" | "RIDER" | "ADMIN";

export type AuthUser = {
  id: number;
  username: string;
  email: string;
  phone_number: string | null;
  role: AccountRole;
  profile_photo?: string | null;
  is_verified: boolean;
  created_at?: string;
};

export type RegistrationPayload = {
  username: string;
  email: string;
  phone_number: string;
  password: string;
  password2: string;
  role: Exclude<AccountRole, "ADMIN">;
};

export type VerifiedRegistrationPayload = RegistrationPayload & {
  verification_code: string;
};

export type ProfileUpdatePayload = {
  email: string;
  phone_number: string;
  profile_photo?: File;
};

export type PasswordChangePayload = {
  current_password: string;
  new_password: string;
  confirm_password: string;
};
