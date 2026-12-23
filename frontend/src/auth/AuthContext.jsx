import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { apiClient } from "../api/apiClient";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      if (!apiClient.getToken()) {
        if (active) setLoading(false);
        return;
      }

      try {
        const payload = await apiClient.me();
        if (active) setUser(payload.user);
      } catch {
        apiClient.clearToken();
      } finally {
        if (active) setLoading(false);
      }
    }

    restoreSession();
    return () => {
      active = false;
    };
  }, []);

  async function login(credentials) {
    const payload = await apiClient.login(credentials);
    apiClient.setToken(payload.access_token);
    setUser(payload.user);
  }

  async function register(details) {
    const payload = await apiClient.register(details);
    apiClient.setToken(payload.access_token);
    setUser(payload.user);
  }

  async function logout() {
    try {
      await apiClient.logout();
    } finally {
      apiClient.clearToken();
      setUser(null);
    }
  }

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
