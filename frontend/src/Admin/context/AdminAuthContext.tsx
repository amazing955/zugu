import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { adminLogin, getAdminProfile, logoutAdmin } from "../services/adminApi";
import { clearAdminTokens, getAdminAccessToken, getAdminRefreshToken, storeAdminTokens } from "../services/adminAuth";

type AdminUser = { id: number; username: string; role: string; first_name?: string; last_name?: string; is_staff?: boolean; is_superuser?: boolean };
type ContextValue = {
  user: AdminUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const Context = createContext<ContextValue | null>(null);

export function AdminAuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(Boolean(getAdminAccessToken()));

  useEffect(() => {
    if (!getAdminAccessToken()) {
      setLoading(false);
      return;
    }
    getAdminProfile()
      .then(setUser)
      .catch(() => {
        clearAdminTokens();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username: string, password: string) => {
    const session = await adminLogin(username, password);
    storeAdminTokens(session.access, session.refresh);
    const profile = await getAdminProfile();
    if (profile.role !== "ADMIN" && !profile.is_staff && !profile.is_superuser) {
      clearAdminTokens();
      throw new Error("This account is not authorized for the Operations Centre.");
    }
    setUser(profile);
  };

  const logout = async () => {
    if (getAdminRefreshToken()) await logoutAdmin(getAdminRefreshToken()!);
    clearAdminTokens();
    setUser(null);
  };

  const value = useMemo(() => ({ user, loading, login, logout }), [user, loading]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useAdminAuth() {
  const context = useContext(Context);
  if (!context) throw new Error("Admin auth context is unavailable.");
  return context;
}
