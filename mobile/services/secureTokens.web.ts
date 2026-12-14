let accessToken: string | null = null;
let refreshToken: string | null = null;

export async function readAccessToken() {
  return accessToken;
}

export async function readRefreshToken() {
  return refreshToken;
}

export async function saveTokens(access: string, refresh: string) {
  accessToken = access;
  refreshToken = refresh;
}

export async function saveAccessToken(access: string) {
  accessToken = access;
}

export async function clearTokens() {
  accessToken = null;
  refreshToken = null;
}
