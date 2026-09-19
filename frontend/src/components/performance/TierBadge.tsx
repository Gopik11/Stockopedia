import type { AlphaTier } from "../../api/types";

const TIER_STYLES: Record<AlphaTier, string> = {
  "Tier 1 (High Alpha)": "bg-green-100 text-green-700",
  "Tier 2 (Medium Alpha)": "bg-amber-100 text-amber-700",
  "Tier 3 (Low Alpha)": "bg-slate-200 text-slate-600",
};

export function TierBadge({ tier }: { tier: AlphaTier }) {
  return <span className={`rounded-full px-3 py-1 text-xs font-semibold ${TIER_STYLES[tier]}`}>{tier}</span>;
}
