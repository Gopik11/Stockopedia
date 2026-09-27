import { apiRequest } from "./client";

export interface RegisterInput {
  email: string;
  password: string;
  org_name?: string;
  plan_code?: "mini" | "enterprise";
}

export interface LoginInput {
  email: string;
  password: string;
  org_id?: string;
}

export interface UserRead {
  id: string;
  email: string;
  created_at: string;
}

export interface OrgRead {
  id: string;
  name: string;
  slug: string;
}

export interface EntitlementsRead {
  edition: string;
  access: boolean;
  grace: boolean;
  features: Record<string, boolean>;
  plan_code: string | null;
  status: string | null;
  role: string | null;
  seats_used: number;
  seat_limit: number | null;
  accounts_used: number;
  account_limit: number | null;
  entitlements_ver: number;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  org: OrgRead | null;
  entitlements: EntitlementsRead | null;
}

export interface RegisterResponse {
  user: UserRead;
  access_token: string;
  refresh_token: string;
  token_type: string;
  org: OrgRead | null;
  entitlements: EntitlementsRead | null;
}

export interface MeResponse extends UserRead {
  org: OrgRead | null;
  entitlements: EntitlementsRead | null;
  is_platform_admin: boolean;
  platform_role: string | null;
}

export const authApi = {
  register: (input: RegisterInput) =>
    apiRequest<RegisterResponse>("/auth/register", { method: "POST", body: input, skipAuthRefresh: true }),

  login: (input: LoginInput) =>
    apiRequest<TokenResponse>("/auth/login", { method: "POST", body: input, skipAuthRefresh: true }),

  refresh: (refreshToken: string) =>
    // The backend rotates the refresh token on every call — the response
    // always carries a *new* one, which the caller must persist in place of
    // the old (see AuthProvider.refreshAccessToken and api/client.ts's
    // internal 401-triggered refresh).
    apiRequest<TokenResponse>("/auth/refresh", {
      method: "POST",
      body: { refresh_token: refreshToken },
      skipAuthRefresh: true,
    }),

  switchOrg: (orgId: string) => apiRequest<TokenResponse>("/auth/switch-org", { method: "POST", body: { org_id: orgId } }),

  me: () => apiRequest<MeResponse>("/auth/me"),

  logout: (refreshToken: string) =>
    apiRequest<void>("/auth/logout", { method: "POST", body: { refresh_token: refreshToken }, skipAuthRefresh: true }),
};
