import type { AuthEntitlements } from "../auth/AuthContext";

export interface NavItem {
  to: string;
  label: string;
}

/** The Mini edition's full nav — every account, on every plan, sees these.
 * Everything else in the app (see LAB_NAV) is an Enterprise-only "Lab" module:
 * older/experimental pages kept revivable rather than deleted, per the
 * product rule that nothing gets removed, only regated. */
export const MINI_NAV: NavItem[] = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/holdings", label: "Holdings" },
  { to: "/tax", label: "Tax" },
  { to: "/guide", label: "Guide" },
  { to: "/attribution", label: "Performance" },
  { to: "/risk-monitor", label: "Risk" },
  { to: "/alerts", label: "Alerts & Health" },
  { to: "/optimize", label: "Optimization" },
  { to: "/data-validation", label: "Data Validation" },
  { to: "/weekly-report", label: "Weekly Report" },
  { to: "/broker-sync", label: "Broker Sync" },
];

export const LAB_NAV: NavItem[] = [
  { to: "/analytics", label: "Analytics" },
  { to: "/scenarios", label: "Scenario Simulator" },
  { to: "/ai", label: "AI Console" },
  { to: "/factors", label: "Factor Model" },
  { to: "/daily-briefing", label: "AI Daily Briefing" },
  { to: "/live-market", label: "Live Market" },
  { to: "/ai-live-monitor", label: "AI Live Monitor" },
  { to: "/predict/volatility", label: "Volatility Forecast" },
  { to: "/predict/regime", label: "Regime Detection" },
  { to: "/predict/factors", label: "Factor Forecast" },
  { to: "/predict/stress", label: "Correlation & Stress" },
  { to: "/predict/signals", label: "ML Signals" },
  { to: "/predict/portfolio-risk", label: "Predictive Portfolio Risk" },
  { to: "/predict/insights", label: "AI Predictive Insights" },
  { to: "/daily-intelligence", label: "Daily Intelligence" },
  { to: "/signal-intelligence", label: "Signal Intelligence" },
  { to: "/portfolio-optimization", label: "Portfolio Optimization" },
  { to: "/model-portfolio", label: "Model Portfolio Builder" },
  { to: "/benchmark", label: "Benchmark Comparison" },
  { to: "/stock-signals", label: "Stock Signals" },
  { to: "/hidden-gems", label: "Hidden Gems" },
];

function hasLabAccess(entitlements: AuthEntitlements | null | undefined): boolean {
  return Boolean(entitlements?.features?.labs);
}

export function visibleNav(entitlements: AuthEntitlements | null | undefined): { mini: NavItem[]; lab: NavItem[] } {
  return { mini: MINI_NAV, lab: hasLabAccess(entitlements) ? LAB_NAV : [] };
}

export function isLabRoute(pathname: string): boolean {
  return LAB_NAV.some((item) => pathname === item.to || pathname.startsWith(`${item.to}/`));
}

/** True if the given route is allowed for these entitlements. A Mini account
 * hitting a Lab path is redirected to the upgrade page rather than seeing a
 * 404 — the route exists, it's just not part of their plan. */
export function guardRoute(pathname: string, entitlements: AuthEntitlements | null | undefined): boolean {
  if (!isLabRoute(pathname)) return true;
  return hasLabAccess(entitlements);
}
