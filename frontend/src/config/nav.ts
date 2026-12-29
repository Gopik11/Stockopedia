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
 * Performance points at Benchmark Comparison (real holdings vs index).
 * The paste-based Attribution calculator stays under Lab. */
export const MINI_NAV: NavItem[] = [
  { to: "/dashboard", label: "Daily Intelligence" },
  { to: "/market", label: "Market" },
  { to: "/holdings", label: "Holdings" },
  { to: "/watchlist", label: "Watchlist" },
  { to: "/tax", label: "Tax" },
  { to: "/guide", label: "Guide" },
  { to: "/benchmark", label: "Performance" },
  { to: "/risk-monitor", label: "Risk" },
  { to: "/alerts", label: "Alerts & Health" },
  { to: "/optimize", label: "Optimization" },
  { to: "/weekly-report", label: "Weekly Report" },
  { to: "/broker-sync", label: "Broker Sync", requires: "broker_import" },
];

export const LAB_NAV: NavItem[] = [
  { to: "/synthetic-screener", label: "Synthetic Screener" },
  { to: "/synthetic-research", label: "Synthetic Research" },
  { to: "/synthetic-factors", label: "Synthetic Factor Rankings" },
  { to: "/attribution", label: "Attribution Calculator" },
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
  { to: "/stock-signals", label: "Stock Signals", requires: "research" },
  { to: "/hidden-gems", label: "Hidden Gems", requires: "research" },
  { to: "/agentic-research", label: "Agentic Research", requires: "research" },
  { to: "/classic-dashboard", label: "Classic Dashboard" },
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

export function isMarketBlockedRoute(pathname: string, market: MarketProfile = getActiveMarket()): boolean {
  return [...MINI_NAV, ...LAB_NAV].some((item) => matches(item, pathname) && !marketAllows(item, market));
}

export function guardRoute(pathname: string, entitlements: AuthEntitlements | null | undefined): boolean {
  if (!isLabRoute(pathname)) return true;
  return hasLabAccess(entitlements);
}
