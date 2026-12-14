import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  changeAccountPassword,
  getCurrentUser,
  loginAccount,
  logoutAccount,
  registerAccount,
  requestPhoneVerification,
  updateCurrentUser,
} from "../services/api/accounts";
import {
  AUTH_EXPIRED_EVENT,
  clearTokens,
  getAccessToken,
  getRefreshToken,
  storeTokens,
} from "../services/api/client";
import type {
  AuthUser,
  PasswordChangePayload,
  ProfileUpdatePayload,
  RegistrationPayload,
} from "../types/auth";

type AuthContextValue = {
  user: AuthUser | null;
  isLoading: boolean;
  initializationError: string | null;
  login: (username: string, password: string) => Promise<AuthUser>;
  beginRegistration: (payload: RegistrationPayload) => Promise<void>;
  verifyRegistration: (code: string) => Promise<AuthUser>;
  resendRegistrationCode: () => Promise<void>;
  pendingPhoneNumber: string | null;
  updateProfile: (payload: ProfileUpdatePayload) => Promise<AuthUser>;
  changePassword: (payload: PasswordChangePayload) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "The account service could not be reached.";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [pendingRegistration, setPendingRegistration] = useState<RegistrationPayload | null>(null);
  const [isLoading, setIsLoading] = useState(Boolean(getAccessToken() || getRefreshToken()));
  const [initializationError, setInitializationError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const onAuthenticationExpired = () => {
      if (!active) return;
      setUser(null);
      setIsLoading(false);
    };

    window.addEventListener(AUTH_EXPIRED_EVENT, onAuthenticationExpired);

    if (!getAccessToken() && !getRefreshToken()) {
      setIsLoading(false);
      return () => {
        active = false;
        window.removeEventListener(AUTH_EXPIRED_EVENT, onAuthenticationExpired);
      };
    }

    getCurrentUser()
      .then((currentUser) => {
        if (active) setUser(currentUser);
      })
      .catch((error: unknown) => {
        if (active) setInitializationError(errorMessage(error));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, onAuthenticationExpired);
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const session = await loginAccount(username, password);
    storeTokens(session.access, session.refresh);
    setInitializationError(null);
    setUser(session.user);
    return session.user;
  }, []);

  const beginRegistration = useCallback(
    async (payload: RegistrationPayload) => {
      await requestPhoneVerification(payload.phone_number);
      setPendingRegistration(payload);
    },
    [],
  );

  const verifyRegistration = useCallback(
    async (verification_code: string) => {
      if (!pendingRegistration) throw new Error("Start registration again to request a new code.");
      await registerAccount({ ...pendingRegistration, verification_code });
      setPendingRegistration(null);
      return login(pendingRegistration.username, pendingRegistration.password);
    },
    [login, pendingRegistration],
  );

  const resendRegistrationCode = useCallback(async () => {
    if (!pendingRegistration) throw new Error("Start registration again to request a new code.");
    await requestPhoneVerification(pendingRegistration.phone_number);
  }, [pendingRegistration]);

  const updateProfile = useCallback(async (payload: ProfileUpdatePayload) => {
    const updatedUser = await updateCurrentUser(payload);
    setUser(updatedUser);
    return updatedUser;
  }, []);

  const changePassword = useCallback(async (payload: PasswordChangePayload) => {
    await changeAccountPassword(payload);
    clearTokens();
    setUser(null);
  }, []);

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    try {
      if (refresh) await logoutAccount(refresh);
    } finally {
      clearTokens();
      setUser(null);
    }
  }, []);

  const pendingPhoneNumber = pendingRegistration?.phone_number ?? null;

  const value = useMemo(
    () => ({
      user,
      isLoading,
      initializationError,
      login,
      beginRegistration,
      verifyRegistration,
      resendRegistrationCode,
      pendingPhoneNumber,
      updateProfile,
      changePassword,
      logout,
    }),
    [
      user,
      isLoading,
      initializationError,
      login,
      beginRegistration,
      verifyRegistration,
      resendRegistrationCode,
      pendingPhoneNumber,
      updateProfile,
      changePassword,
      logout,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within an AuthProvider.");
  return context;
}
