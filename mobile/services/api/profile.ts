import { apiClient } from "./client";
import type { CurrentUserResponse } from "../../types/auth";

export async function fetchCurrentUser() {
  const response = await apiClient.get<CurrentUserResponse>("/accounts/me/");
  return response.data.user;
}
