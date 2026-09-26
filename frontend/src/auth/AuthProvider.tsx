import { useCallback, useMemo, useState, type ReactNode } from "react";
import { authApi } from "../api/auth";
import { clearStoredAuth, readStoredAuth, writeStoredAuth } from "../api/client";
import { AuthContext, type AuthEntitlements, type AuthOrg, type AuthState, type AuthUser } from "./AuthContext";

function loadInitialState(): AuthState {
  const stored = readStoredAuth();
  return {
    accessToken: stored.access_token,
    refreshToken: stored.refresh_token,
    currentUser: stored.user,
    org: stored.org,
    entitlements: stored.entitlements,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() => loadInitialState());

  const applyAuth = useCallback(
    (
      accessToken: string | null,
      refreshToken: string | null,
      currentUser: AuthUser | null,
      org: AuthOrg | null,
      entitlements: AuthEntitlements | null,
    ) => {
      // Written to localStorage synchronously (not via a reactive effect) so that an
      // immediately-following apiRequest call — e.g. fetching the profile right after
      // login — reads the fresh token rather than racing a deferred effect.
      writeStoredAuth({ access_token: accessToken, refresh_token: refreshToken, user: currentUser, org, entitlements });
      setState({ accessToken, refreshToken, currentUser, org, entitlements });
    },
    [],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await authApi.login({ email, password });
      applyAuth(tokens.access_token, tokens.refresh_token, null, tokens.org, tokens.entitlements);
      const me = await authApi.me();
      applyAuth(
        tokens.access_token,
        tokens.refresh_token,
        { id: me.id, email: me.email, is_platform_admin: me.is_platform_admin, platform_role: me.platform_role },
        me.org,
        me.entitlements,
      );
    },
    [applyAuth],
  );

  const register = useCallback(
    async (email: string, password: string, orgName?: string, planCode?: "mini" | "enterprise") => {
      const result = await authApi.register({ email, password, org_name: orgName, plan_code: planCode });
      applyAuth(
        result.access_token,
        result.refresh_token,
        { id: result.user.id, email: result.user.email },
        result.org,
        result.entitlements,
      );
    },
    [applyAuth],
  );

  const logout = useCallback(() => {
    // Best-effort: revoke the refresh token server-side so it can't be
    // replayed, but the user is signed out locally regardless of whether
    // this call succeeds — a network failure here shouldn't trap them in a
    // session they just asked to leave.
    if (state.refreshToken) {
      authApi.logout(state.refreshToken).catch(() => {});
    }
    clearStoredAuth();
    setState({ accessToken: null, refreshToken: null, currentUser: null, org: null, entitlements: null });
  }, [state.refreshToken]);

  const refreshAccessToken = useCallback(async () => {
    if (!state.refreshToken) throw new Error("No refresh token available");
    const result = await authApi.refresh(state.refreshToken);
    // The backend rotates the refresh token on every call — persisting the
    // stale one here would make the *next* refresh look like a replay and
    // sign the whole session out (see app.auth.service.refresh_access_token).
    applyAuth(result.access_token, result.refresh_token, state.currentUser, result.org, result.entitlements);
  }, [applyAuth, state.refreshToken, state.currentUser]);

  const switchOrg = useCallback(
    async (orgId: string) => {
      const tokens = await authApi.switchOrg(orgId);
      applyAuth(tokens.access_token, tokens.refresh_token, state.currentUser, tokens.org, tokens.entitlements);
    },
    [applyAuth, state.currentUser],
  );

  const isAuthenticated = useCallback(() => state.accessToken !== null, [state.accessToken]);

  const value = useMemo(
    () => ({ ...state, login, register, logout, refreshAccessToken, switchOrg, isAuthenticated }),
    [state, login, register, logout, refreshAccessToken, switchOrg, isAuthenticated],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
