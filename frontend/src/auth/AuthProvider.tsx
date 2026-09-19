import { useCallback, useMemo, useState, type ReactNode } from "react";
import { authApi } from "../api/auth";
import { clearStoredAuth, readStoredAuth, writeStoredAuth } from "../api/client";
import { AuthContext, type AuthState, type AuthUser } from "./AuthContext";

function loadInitialState(): AuthState {
  const stored = readStoredAuth();
  return {
    accessToken: stored.access_token,
    refreshToken: stored.refresh_token,
    currentUser: stored.user,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() => loadInitialState());

  const applyAuth = useCallback(
    (accessToken: string | null, refreshToken: string | null, currentUser: AuthUser | null) => {
      // Written to localStorage synchronously (not via a reactive effect) so that an
      // immediately-following apiRequest call — e.g. fetching the profile right after
      // login — reads the fresh token rather than racing a deferred effect.
      writeStoredAuth({ access_token: accessToken, refresh_token: refreshToken, user: currentUser });
      setState({ accessToken, refreshToken, currentUser });
    },
    [],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await authApi.login({ email, password });
      applyAuth(tokens.access_token, tokens.refresh_token, null);
      const me = await authApi.me();
      applyAuth(tokens.access_token, tokens.refresh_token, { id: me.id, email: me.email });
    },
    [applyAuth],
  );

  const register = useCallback(
    async (email: string, password: string) => {
      const result = await authApi.register({ email, password });
      applyAuth(result.access_token, result.refresh_token, { id: result.user.id, email: result.user.email });
    },
    [applyAuth],
  );

  const logout = useCallback(() => {
    clearStoredAuth();
    setState({ accessToken: null, refreshToken: null, currentUser: null });
  }, []);

  const refreshAccessToken = useCallback(async () => {
    if (!state.refreshToken) throw new Error("No refresh token available");
    const result = await authApi.refresh(state.refreshToken);
    applyAuth(result.access_token, state.refreshToken, state.currentUser);
  }, [applyAuth, state.refreshToken, state.currentUser]);

  const isAuthenticated = useCallback(() => state.accessToken !== null, [state.accessToken]);

  const value = useMemo(
    () => ({ ...state, login, register, logout, refreshAccessToken, isAuthenticated }),
    [state, login, register, logout, refreshAccessToken, isAuthenticated],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
