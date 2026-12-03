import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authService } from "../services/authService";
import { organizationService } from "../services/organizationService";
import { tokenStorage } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [organization, setOrganization] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const access = tokenStorage.getAccess();
    if (!access) {
      setUser(null);
      setOrganization(null);
      setLoading(false);
      return;
    }
    try {
      const me = await authService.getMe();
      setUser(me);
      if (me.organization) {
        const org = await organizationService.getCurrent();
        setOrganization(org);
      }
    } catch {
      tokenStorage.clear();
      setUser(null);
      setOrganization(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
    const handleExpired = () => {
      setUser(null);
      setOrganization(null);
    };
    window.addEventListener("auth:session-expired", handleExpired);
    return () => window.removeEventListener("auth:session-expired", handleExpired);
  }, [loadSession]);

  const login = async (email, password) => {
    const data = await authService.login({ email, password });
    tokenStorage.setTokens(data.tokens);
    setUser(data.user);
    if (data.user.organization) {
      const org = await organizationService.getCurrent();
      setOrganization(org);
    }
    return data.user;
  };

  const register = async (payload) => {
    const data = await authService.register(payload);
    tokenStorage.setTokens(data.tokens);
    setUser(data.user);
    if (data.user.organization) {
      const org = await organizationService.getCurrent();
      setOrganization(org);
    }
    return data.user;
  };

  const logout = async () => {
    const refresh = tokenStorage.getRefresh();
    try {
      if (refresh) await authService.logout(refresh);
    } catch {
      // Ignore logout network failures and clear local session
    } finally {
      tokenStorage.clear();
      setUser(null);
      setOrganization(null);
    }
  };

  const hasRole = (...roles) => {
    if (!user?.roles) return false;
    if (user.roles.includes("SUPER_ADMIN")) return true;
    return roles.some((r) => user.roles.includes(r));
  };

  const currency = organization?.currency || "USD";

  return (
    <AuthContext.Provider
      value={{
        user,
        organization,
        currency,
        loading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout,
        hasRole,
        refreshSession: loadSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
