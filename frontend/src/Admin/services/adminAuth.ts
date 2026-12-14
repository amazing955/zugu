const ACCESS_KEY = "zugu_admin_access";
const REFRESH_KEY = "zugu_admin_refresh";

export function getAdminAccessToken() { return localStorage.getItem(ACCESS_KEY); }
export function getAdminRefreshToken() { return localStorage.getItem(REFRESH_KEY); }
export function storeAdminTokens(access: string, refresh: string) {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}
export function clearAdminTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}
