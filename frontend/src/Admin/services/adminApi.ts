import { clearAdminTokens, getAdminAccessToken, getAdminRefreshToken, storeAdminTokens } from "./adminAuth";

const API_ROOT = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  const token = getAdminAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && typeof options.body === "string") headers.set("Content-Type", "application/json");

  let response = await fetch(`${API_ROOT}${path}`, { ...options, headers });
  if (response.status === 401 && getAdminRefreshToken()) {
    const refreshResponse = await fetch(`${API_ROOT}/accounts/token/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: getAdminRefreshToken() }),
    });
    if (refreshResponse.ok) {
      const refreshData = await refreshResponse.json();
      storeAdminTokens(refreshData.access, getAdminRefreshToken()!);
      headers.set("Authorization", `Bearer ${refreshData.access}`);
      response = await fetch(`${API_ROOT}${path}`, { ...options, headers });
    } else {
      clearAdminTokens();
      window.location.href = "/admin/login";
    }
  }
  if (!response.ok) {
    const payload = await response.text();
    let message = `Request failed (${response.status})`;
    try {
      const json = JSON.parse(payload);
      message = json.message || json.detail || JSON.stringify(json);
    } catch {
      if (payload) message = payload;
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export const adminRequest = request;

export async function adminLogin(username: string, password: string) {
  return request<{ access: string; refresh: string }>("/accounts/login/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function getAdminProfile() {
  const response = await request<{ user: { id: number; username: string; role: string; first_name?: string; last_name?: string; is_staff?: boolean; is_superuser?: boolean } }>("/accounts/me/");
  return response.user;
}

export async function logoutAdmin(refresh: string) {
  await request("/accounts/logout/", { method: "POST", body: JSON.stringify({ refresh }) });
}
