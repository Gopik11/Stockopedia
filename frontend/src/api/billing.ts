import { apiRequest } from "./client";

export interface PublicPlan {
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

export const billingApi = {
  // Public — no auth required, and the backend only ever returns is_public
  // plans here (never "internal"), so this is safe to call from the
  // logged-out pricing page.
  listPublicPlans: () => apiRequest<PublicPlan[]>("/billing/plans"),
};
