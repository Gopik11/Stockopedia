import type { EntitlementsRead } from "./auth";
import { apiRequest } from "./client";

export interface OrgSummary {
  id: string;
  name: string;
  slug: string;
  status: string;
  plan_code: string | null;
  subscription_status: string | null;
  created_at: string;
}

export interface OrgDetail extends OrgSummary {
  edition_override: string | null;
  seat_limit_override: number | null;
  account_limit_override: number | null;
  entitlements_ver: number;
  entitlements: EntitlementsRead;
}

export interface PlanRead {
  code: string;
  name: string;
  edition: string;
  price_cents: number;
  currency: string;
  interval: string;
  trial_days: number;
  seat_limit: number | null;
  features: Record<string, boolean>;
}

export interface AuditLogEntry {
  id: string;
  actor_user_id: string | null;
  org_id: string | null;
  action: string;
  target: string | null;
  meta: Record<string, unknown>;
  created_at: string;
}

/** POST /platform/orgs — create a workspace on a plan (e.g. Enterprise),
 * optionally owned by an existing user (they must have registered first). */
export interface ProvisionOrgInput {
  name: string;
  plan_code: string;
  status?: string;
  seats?: number;
  account_limit?: number;
  owner_email?: string;
}

export type StaffRole = "superadmin" | "billing_ops";

/** A one-time set-password token, shown once; see setPasswordLink(). */
export interface PasswordLink {
  token: string;
  purpose: "setup" | "reset";
  expires_at: string;
}

export interface AddStaffResponse {
  user: UserSummary;
  setup_link: PasswordLink | null;
}

/** The link to hand someone: the token rides in the #fragment, never sent to a server. */
export function setPasswordLink(token: string): string {
  return `${window.location.origin}/set-password#token=${token}`;
}

export interface PatchSubscriptionInput {
  plan_code?: string;
  status?: string;
  seats?: number;
  cancel_at_period_end?: boolean;
  edition_override?: string;
  seat_limit_override?: number;
  account_limit_override?: number;
}

export interface UserSummary {
  id: string;
  email: string;
  is_platform_admin: boolean;
  platform_role: string | null;
  disabled_at: string | null;
  last_org_id: string | null;
  created_at: string;
}

export interface OpsReport {
  total_orgs: number;
  total_users: number;
  platform_admin_count: number;
  orgs_by_plan: Record<string, number>;
  orgs_by_subscription_status: Record<string, number>;
  new_orgs_last_7_days: number;
  new_orgs_last_30_days: number;
  total_seats_used: number;
  estimated_mrr_cents: number;
  disabled_user_count: number;
}

export const platformApi = {
  listOrgs: (q?: string) => apiRequest<OrgSummary[]>("/platform/orgs", { query: { q } }),
  getOrg: (orgId: string) => apiRequest<OrgDetail>(`/platform/orgs/${orgId}`),
  patchSubscription: (orgId: string, payload: PatchSubscriptionInput) =>
    apiRequest<OrgDetail>(`/platform/orgs/${orgId}/subscription`, { method: "PATCH", body: payload }),
  listPlans: () => apiRequest<PlanRead[]>("/platform/plans"),
  provisionOrg: (payload: ProvisionOrgInput) =>
    apiRequest<OrgDetail>("/platform/orgs", { method: "POST", body: payload }),
  listAudit: (orgId?: string) => apiRequest<AuditLogEntry[]>("/platform/audit", { query: { org_id: orgId } }),
  listUsers: (q?: string) => apiRequest<UserSummary[]>("/platform/users", { query: { q } }),
  disableUser: (userId: string) => apiRequest<UserSummary>(`/platform/users/${userId}/disable`, { method: "POST" }),
  enableUser: (userId: string) => apiRequest<UserSummary>(`/platform/users/${userId}/enable`, { method: "POST" }),
  addStaff: (email: string, platformRole: StaffRole) =>
    apiRequest<AddStaffResponse>("/platform/staff", { method: "POST", body: { email, platform_role: platformRole } }),
  setPlatformRole: (userId: string, platformRole: StaffRole | null) =>
    apiRequest<UserSummary>(`/platform/users/${userId}/platform-role`, { method: "PATCH", body: { platform_role: platformRole } }),
  issuePasswordLink: (userId: string) =>
    apiRequest<PasswordLink>(`/platform/users/${userId}/password-link`, { method: "POST" }),
  getOpsReport: () => apiRequest<OpsReport>("/platform/reports/overview"),
};
