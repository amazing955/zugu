const ACCESS_TOKEN_KEY = "zugu_access_token";
const REFRESH_TOKEN_KEY = "zugu_refresh_token";
export const AUTH_EXPIRED_EVENT = "zugu:auth-expired";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");
const ACCOUNTS_API_URL = `${API_BASE_URL}/accounts`;

type RequestOptions = RequestInit & {
  json?: unknown;
};

type ErrorPayload = Record<string, unknown> | string | null;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly payload: ErrorPayload,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function storeTokens(access: string, refresh: string) {
  localStorage.setItem(ACCESS_TOKEN_KEY, access);
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}

function messageFromPayload(payload: ErrorPayload, status: number) {
  if (typeof payload === "string") return payload;
  if (!payload) return `Request failed (${status}).`;

  const detail = payload.detail ?? payload.message;
  if (typeof detail === "string") return detail;

  const messages = Object.entries(payload).flatMap(([field, value]) => {
    const values = Array.isArray(value) ? value : [value];
    return values.flatMap((item) => {
      if (typeof item === "string") return [`${field}: ${item}`];
      if (item && typeof item === "object") return [`${field}: ${JSON.stringify(item)}`];
      return [];
    });
  });

  return messages.length ? messages.join(" ") : `Request failed (${status}).`;
}

async function readPayload(response: Response): Promise<ErrorPayload> {
  const text = await response.text();
  if (!text) return null;

  try {
    const payload: unknown = JSON.parse(text);
    if (typeof payload === "string") return payload;
    if (payload && typeof payload === "object" && !Array.isArray(payload)) {
      return payload as Record<string, unknown>;
    }
    return null;
  } catch (error) {
    if (error instanceof SyntaxError) {
      return text;
    }
    throw error;
  }
}

async function responseError(response: Response) {
  const payload = await readPayload(response);
  return new ApiError(messageFromPayload(payload, response.status), response.status, payload);
}

let refreshTask: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refresh = getRefreshToken();
  if (!refresh) {
    throw new ApiError("Your session has expired. Please log in again.", 401, null);
  }

  if (!refreshTask) {
    refreshTask = (async () => {
      const response = await fetch(`${ACCOUNTS_API_URL}/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh }),
      });

      if (!response.ok) throw await responseError(response);

      const payload: unknown = await response.json();
      if (
        !payload ||
        typeof payload !== "object" ||
        !("access" in payload) ||
        typeof payload.access !== "string"
      ) {
        throw new Error("The token refresh response did not include an access token.");
      }

      localStorage.setItem(ACCESS_TOKEN_KEY, payload.access);
      return payload.access;
    })().finally(() => {
      refreshTask = null;
    });
  }

  return refreshTask;
}

function notifyAuthenticationExpired() {
  clearTokens();
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}

async function send(path: string, options: RequestOptions, accessToken?: string) {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (accessToken) headers.set("Authorization", "Bearer " + accessToken);

  let body = options.body;
  if (options.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.json);
  } else if (body && !(body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  return fetch(`${ACCOUNTS_API_URL}/${path}`, {
    ...options,
    headers,
    body,
  });
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const accessToken = getAccessToken();
  let response = await send(path, options, accessToken || undefined);

  if (response.status === 401) {
    const originalError = await responseError(response);
    if (!getRefreshToken()) {
      notifyAuthenticationExpired();
      throw originalError;
    }

    try {
      const refreshedAccessToken = await refreshAccessToken();
      response = await send(path, options, refreshedAccessToken);
    } catch (error) {
      notifyAuthenticationExpired();
      throw error;
    }
  }

  if (!response.ok) throw await responseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function mediaUrl(path: string | null | undefined) {
  if (!path) return undefined;
  if (/^(https?:)?\/\//i.test(path)) return path;
  return new URL(path, new URL(API_BASE_URL, window.location.origin)).toString();
}
