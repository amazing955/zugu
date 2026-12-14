import axios, {
  AxiosError,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";
import {
  clearTokens,
  readAccessToken,
  readRefreshToken,
  saveAccessToken,
} from "../secureTokens";

const configuredBaseUrl = process.env.EXPO_PUBLIC_API_BASE_URL?.trim();
export const API_BASE_URL = (configuredBaseUrl || "http://10.0.2.2:8000/api").replace(/\/+$/, "");

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
  skipAuthRefresh?: boolean;
}

interface AuthRequestConfig extends AxiosRequestConfig {
  skipAuthRefresh?: boolean;
}

interface RefreshResponse {
  access: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly details: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function messageFromPayload(payload: unknown, fallback: string) {
  if (typeof payload === "string" && payload.trim()) {
    const message = payload.trim();
    return message.length <= 240 && !message.startsWith("<") ? message : fallback;
  }
  if (!payload || typeof payload !== "object") return fallback;

  const record = payload as Record<string, unknown>;
  const detail = record.detail ?? record.message;
  if (typeof detail === "string" && detail.trim()) {
    const message = detail.trim();
    return message.length <= 240 ? message : fallback;
  }

  const messages = Object.entries(record).flatMap(([field, value]) => {
    const values = Array.isArray(value) ? value : [value];
    return values.flatMap((item) => (typeof item === "string" ? [`${field}: ${item}`] : []));
  });
  return messages.length ? messages.join(" ") : fallback;
}

export function toApiError(error: unknown) {
  if (error instanceof ApiError) return error;
  if (!axios.isAxiosError(error)) {
    return new ApiError(
      error instanceof Error ? error.message : "The service could not be reached.",
      null,
      null,
    );
  }

  const axiosError = error as AxiosError<unknown>;
  const status = axiosError.response?.status ?? null;
  const fallback =
    status === null
      ? "Unable to reach ZUGU. Check your connection and try again."
      : status >= 500
        ? "We couldn't complete that request. Please try again shortly."
        : "The request could not be completed.";
  return new ApiError(
    status !== null && status >= 500
      ? fallback
      : messageFromPayload(axiosError.response?.data, fallback),
    status,
    axiosError.response?.data ?? null,
  );
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15_000,
  headers: {
    Accept: "application/json",
    "Content-Type": "application/json",
  },
});

const refreshClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15_000,
  headers: {
    Accept: "application/json",
    "Content-Type": "application/json",
  },
});

let refreshInFlight: Promise<string> | null = null;
let sessionExpiredHandler: (() => void) | null = null;

export function setSessionExpiredHandler(handler: () => void) {
  sessionExpiredHandler = handler;
}

async function refreshAccessToken() {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const refresh = await readRefreshToken();
      if (!refresh) throw new ApiError("Your session has expired. Please log in again.", 401, null);

      const response = await refreshClient.post<RefreshResponse>("/accounts/token/refresh/", {
        refresh,
      });
      if (typeof response.data.access !== "string" || !response.data.access) {
        throw new ApiError("The token refresh response was invalid.", response.status, response.data);
      }

      await saveAccessToken(response.data.access);
      return response.data.access;
    })().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

apiClient.interceptors.request.use(async (config) => {
  const token = await readAccessToken();
  if (token) config.headers.set("Authorization", `Bearer ${token}`);
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<unknown>) => {
    const request = error.config as RetryableRequestConfig | undefined;
    if (error.response?.status === 401 && request?._retry && !request.skipAuthRefresh) {
      await clearTokens();
      sessionExpiredHandler?.();
      return Promise.reject(toApiError(error));
    }
    if (error.response?.status !== 401 || !request || request._retry || request.skipAuthRefresh) {
      return Promise.reject(toApiError(error));
    }

    request._retry = true;
    try {
      await refreshAccessToken();
      return await apiClient(request);
    } catch (refreshError) {
      const refreshApiError = toApiError(refreshError);
      if (refreshApiError.status === 400 || refreshApiError.status === 401 || refreshApiError.status === 403) {
        await clearTokens();
        sessionExpiredHandler?.();
      }
      return Promise.reject(refreshApiError);
    }
  },
);

export function publicAuthConfig(): AuthRequestConfig {
  return { skipAuthRefresh: true };
}
