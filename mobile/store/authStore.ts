import { create } from "zustand";
import * as authApi from "../services/api/auth";
import { clearTokens, readAccessToken, readRefreshToken, saveTokens } from "../services/secureTokens";
import { ApiError, setSessionExpiredHandler, toApiError } from "../services/api/client";
import { queryClient } from "../services/queryClient";
import type { AuthUser, MobileUserRole } from "../types/auth";

interface AuthState {
  user: AuthUser | null;
  selectedRole: MobileUserRole;
  initialized: boolean;
  isLoading: boolean;
  initializationError: string | null;
  setSelectedRole: (role: MobileUserRole) => void;
  initialize: () => Promise<void>;
  login: (username: string, password: string) => Promise<AuthUser>;
  register: (payload: Parameters<typeof authApi.register>[0]) => Promise<AuthUser>;
  googleAuth: (idToken: string, phoneNumber?: string, verificationCode?: string) => Promise<authApi.GoogleAuthResponse>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  selectedRole: "PASSENGER",
  initialized: false,
  isLoading: false,
  initializationError: null,

  setSelectedRole: (selectedRole) => set({ selectedRole }),

  initialize: async () => {
    set({ isLoading: true, initializationError: null });
    try {
      const access = await readAccessToken();
      const refresh = await readRefreshToken();
      if (!access && !refresh) return;
      const user = await authApi.getCurrentUser();
      if (user.role === "ADMIN") {
        await clearTokens();
        throw new ApiError("Administrator accounts are not supported in the mobile app.", 403, null);
      }
      set({ user, selectedRole: user.role });
    } catch (error) {
      const apiError = toApiError(error);
      if (apiError.status === 400 || apiError.status === 401 || apiError.status === 403) {
        await clearTokens();
      }
      set({ initializationError: apiError.message, user: null });
    } finally {
      set({ initialized: true, isLoading: false });
    }
  },

  login: async (username, password) => {
    set({ isLoading: true, initializationError: null });
    try {
      const session = await authApi.login({ username, password });
      if (session.user.role === "ADMIN") {
        await clearTokens();
        queryClient.clear();
        set({ user: null });
        throw new ApiError("Administrator accounts are not supported in the mobile app.", 403, null);
      }
      queryClient.clear();
      await saveTokens(session.access, session.refresh);
      set({ user: session.user, selectedRole: session.user.role });
      return session.user;
    } finally {
      set({ isLoading: false });
    }
  },

  register: async (payload) => {
    set({ isLoading: true, initializationError: null });
    try {
      await authApi.register(payload);
      const session = await authApi.login({
        username: payload.username,
        password: payload.password,
      });
      if (session.user.role === "ADMIN") {
        await clearTokens();
        queryClient.clear();
        set({ user: null });
        throw new ApiError("Administrator accounts are not supported in the mobile app.", 403, null);
      }
      queryClient.clear();
      await saveTokens(session.access, session.refresh);
      set({ user: session.user, selectedRole: session.user.role });
      return session.user;
    } finally {
      set({ isLoading: false });
    }
  },

  googleAuth: async (idToken, phoneNumber, verificationCode) => {
    set({ isLoading: true, initializationError: null });
    try {
      const result = await authApi.authenticateWithGoogle(idToken, phoneNumber, verificationCode);
      if (result.access && result.refresh && result.user) {
        if (result.user.role !== "PASSENGER") {
          throw new ApiError("Google sign-in is only available to passenger accounts.", 403, null);
        }
        queryClient.clear();
        await saveTokens(result.access, result.refresh);
        set({ user: result.user, selectedRole: "PASSENGER" });
      }
      return result;
    } finally {
      set({ isLoading: false });
    }
  },

  logout: async () => {
    const refresh = await readRefreshToken();
    try {
      if (refresh) await authApi.logout(refresh);
    } finally {
      await clearTokens();
      queryClient.clear();
      set({ user: null, initializationError: null });
    }
  },
}));

setSessionExpiredHandler(() => {
  queryClient.clear();
  useAuthStore.setState({
    user: null,
    initializationError: "Your session has expired. Log in again to continue.",
    initialized: true,
    isLoading: false,
  });
});
