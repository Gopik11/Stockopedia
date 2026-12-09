import type { AuthEntitlements } from "../auth/AuthContext";
import { getActiveMarket } from "../market/format";
import type { MarketProfile } from "../market/types";

export interface NavItem {
  to: string;
  label: string;
  /** A market-level feature (GET /market `features`) the page needs. Off on
   * the deployment's market = hidden for every plan (e.g. research on India). */
  requires?: "research" | "broker_import" | "langgraph";
}

/** The Mini edition's full nav — every account, on every plan, sees these.
 * Everything else in the app (see LAB_NAV) is an Enterprise-only "Lab" module:
 * older/experimental pages kept revivable rather than deleted, per the
 * product rule that nothing gets removed, only regated.
 *
 * Data Validation is intentionally *not* listed here: it is an operator
 * ingestion console (P0.10 review finding), not a customer workflow. The
 * route remains reachable by direct URL for operators who need it. */
export const MINI_NAV: NavItem[] = [
  { to: "/dashboard", label: "Daily Intelligence" },
  { to: "/market", label: "Market" },
  { to: "/holdings", label: "Holdings" },
  { to: "/watchlist", label: "Watchlist" },
  { to: "/tax", label: "Tax" },
  { to: "/guide", label: "Guide" },
  { to: "/attribution", label: "Performance" },
  { to: "/risk-monitor", label: "Risk" },
  { to: "/alerts", label: "Alerts & Health" },
  { to: "/optimize", label: "Optimization" },
  { to: "/weekly-report", label: "Weekly Report" },
  { to: "/broker-sync", label: "Broker Sync", requires: "broker_import" },
];

export const LAB_NAV: NavItem[] = [
  { to: "/analytics", label: "Analytics" },
  { to: "/scenarios", label: "Scenario Simulator" },
  { to: "/ai", label: "AI Console", requires: "research" },
  { to: "/factors", label: "Factor Model" },
  { to: "/daily-briefing", label: "AI Daily Briefing", requires: "research" },
  { to: "/live-market", label: "Live Market" },
  { to: "/ai-live-monitor", label: "AI Live Monitor", requires: "research" },
  { to: "/predict/volatility", label: "Volatility Forecast" },
  { to: "/predict/regime", label: "Regime Detection" },
  { to: "/predict/factors", label: "Factor Forecast" },
  { to: "/predict/stress", label: "Correlation & Stress" },
  { to: "/predict/signals", label: "ML Signals", requires: "research" },
  { to: "/predict/portfolio-risk", label: "Predictive Portfolio Risk" },
  { to: "/predict/insights", label: "AI Predictive Insights", requires: "research" },
  { to: "/daily-intelligence", label: "Predictive Daily Intelligence", requires: "research" },
  { to: "/signal-intelligence", label: "Signal Intelligence", requires: "research" },
  { to: "/portfolio-optimization", label: "Portfolio Optimization" },
  { to: "/model-portfolio", label: "Model Portfolio Builder" },
  { to: "/benchmark", label: "Benchmark Comparison" },
  { to: "/stock-signals", label: "Stock Signals", requires: "research" },
  { to: "/hidden-gems", label: "Hidden Gems", requires: "research" },
  { to: "/classic-dashboard", label: "Classic Dashboard" },
  // Only where the deployment enables the LangGraph analysis endpoints.
  { to: "/langgraph-analysis", label: "LangGraph Analysis", requires: "langgraph" },
];

function hasLabAccess(entitlements: AuthEntitlements | null | undefined): boolean {
  return Boolean(entitlements?.features?.labs);
}

function matches(item: NavItem, pathname: string): boolean {
  return pathname === item.to || pathname.startsWith(`${item.to}/`);
}

function marketAllows(item: NavItem, market: MarketProfile): boolean {
  if (item.requires === "langgraph") return Boolean(market.capabilities?.langgraph);
  return !item.requires || Boolean(market.features[item.requires]);
}

/** Market AND plan: the plan unlocks the Lab, the market decides which pages
 * this deployment can offer at all. */
export function visibleNav(
  entitlements: AuthEntitlements | null | undefined,
  market: MarketProfile = getActiveMarket(),
): { mini: NavItem[]; lab: NavItem[] } {
  return {
    mini: MINI_NAV.filter((item) => marketAllows(item, market)),
    lab: hasLabAccess(entitlements) ? LAB_NAV.filter((item) => marketAllows(item, market)) : [],
  };
}

export function isLabRoute(pathname: string): boolean {
  return LAB_NAV.some((item) => matches(item, pathname));
}

/** True if no plan can open this route on this market (e.g. Stock Signals on
 * India) — the caller sends the user home rather than to the upgrade page. */
export function isMarketBlockedRoute(pathname: string, market: MarketProfile = getActiveMarket()): boolean {
  return [...MINI_NAV, ...LAB_NAV].some((item) => matches(item, pathname) && !marketAllows(item, market));
}

/** True if the given route is allowed for these entitlements. A Mini account
 * hitting a Lab path is redirected to the upgrade page rather than seeing a
 * 404 — the route exists, it's just not part of their plan. */
export function guardRoute(pathname: string, entitlements: AuthEntitlements | null | undefined): boolean {
  if (!isLabRoute(pathname)) return true;
  return hasLabAccess(entitlements);
}
