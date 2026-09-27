import { createContext } from "react";

export interface AuthUser {
  id: string;
  email: string;
  is_platform_admin?: boolean;
  platform_role?: string | null;
}

export interface AuthOrg {
  id: string;
  name: string;
  slug: string;
}

export interface AuthEntitlements {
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

export interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  currentUser: AuthUser | null;
  org: AuthOrg | null;
  entitlements: AuthEntitlements | null;
}

export interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, orgName?: string, planCode?: "mini" | "enterprise") => Promise<void>;
  logout: () => void;
  refreshAccessToken: () => Promise<void>;
  switchOrg: (orgId: string) => Promise<void>;
  isAuthenticated: () => boolean;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);
