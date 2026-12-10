import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setTokenState] = useState(getToken());
  const [admin, setAdmin] = useState(null);

  const logout = useCallback(() => {
    setToken(null);
    setTokenState(null);
    setAdmin(null);
  }, []);

  const login = useCallback(async (username, password) => {
    const res = await api.login(username, password);
    setToken(res.access_token);
    setTokenState(res.access_token);
    setAdmin(await api.get("/api/admin/me"));
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout); // expired / invalid token -> back to login
  }, [logout]);

  useEffect(() => {
    if (token && !admin) {
      api.get("/api/admin/me").then(setAdmin).catch(() => {});
    }
  }, [token, admin]);

  const value = useMemo(() => ({ token, admin, login, logout }), [token, admin, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
