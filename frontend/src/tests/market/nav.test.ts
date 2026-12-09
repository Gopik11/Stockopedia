import { afterEach, describe, expect, it } from "vitest";
import type { AuthEntitlements } from "../../auth/AuthContext";
import { LAB_NAV, MINI_NAV, guardRoute, isMarketBlockedRoute, visibleNav } from "../../config/nav";
import { setActiveMarket } from "../../market/format";
import { US_MARKET, type MarketProfile } from "../../market/types";

const IN_MARKET: MarketProfile = {
  ...US_MARKET,
  code: "IN",
  brand_name: "StockNova India",
  features: { research: false, broker_import: false, mutual_funds: false, cas_import: false },
};

const enterprise = { access: true, features: { labs: true } } as unknown as AuthEntitlements;
const mini = { access: true, features: { labs: false } } as unknown as AuthEntitlements;
const paths = (items: { to: string }[]) => items.map((item) => item.to);

describe("market AND plan nav gating", () => {
  afterEach(() => setActiveMarket(US_MARKET));

  it("leaves the US nav exactly as before", () => {
    // Everything except deployment opt-ins (LangGraph is off unless enabled).
    const withoutOptIns = LAB_NAV.filter((item) => item.requires !== "langgraph");
    expect(visibleNav(enterprise, US_MARKET)).toEqual({ mini: MINI_NAV, lab: withoutOptIns });
    expect(visibleNav(mini, US_MARKET)).toEqual({ mini: MINI_NAV, lab: [] });
    expect(isMarketBlockedRoute("/stock-signals", US_MARKET)).toBe(false);
    // Performance (real holdings) is Mini; paste Attribution calculator is Lab.
    expect(paths(MINI_NAV)).toContain("/benchmark");
    expect(paths(MINI_NAV)).not.toContain("/attribution");
    expect(paths(LAB_NAV)).toContain("/attribution");
    expect(paths(LAB_NAV)).not.toContain("/benchmark");
  });

  it("hides research and broker pages on India even for Enterprise", () => {
    const { mini: miniNav, lab } = visibleNav(enterprise, IN_MARKET);
    expect(paths(miniNav)).not.toContain("/broker-sync");
    expect(paths(miniNav)).toContain("/tax");
    expect(paths(miniNav)).toContain("/benchmark");
    for (const blocked of ["/stock-signals", "/hidden-gems", "/predict/signals", "/ai", "/signal-intelligence"]) {
      expect(paths(lab)).not.toContain(blocked);
      expect(isMarketBlockedRoute(blocked, IN_MARKET)).toBe(true);
    }
    // Non-research Lab tools stay for Enterprise (Attribution Calculator, not Benchmark).
    expect(paths(lab)).toEqual(expect.arrayContaining(["/scenarios", "/predict/volatility", "/attribution"]));
    expect(paths(lab)).not.toContain("/benchmark");
    expect(isMarketBlockedRoute("/predict/volatility", IN_MARKET)).toBe(false);
    expect(isMarketBlockedRoute("/dashboard", IN_MARKET)).toBe(false);
  });

  it("defaults to the active market", () => {
    setActiveMarket(IN_MARKET);
    expect(paths(visibleNav(enterprise).lab)).not.toContain("/hidden-gems");
    expect(isMarketBlockedRoute("/hidden-gems/whatever")).toBe(true);
    // The plan check itself is unchanged.
    expect(guardRoute("/hidden-gems", mini)).toBe(false);
    expect(guardRoute("/dashboard", mini)).toBe(true);
  });
});

describe("deployment opt-ins", () => {
  it("shows LangGraph Analysis only where the deployment enables it", () => {
    const off = visibleNav(enterprise, US_MARKET).lab.map((item) => item.to);
    expect(off).not.toContain("/langgraph-analysis");
    const on = visibleNav(enterprise, { ...US_MARKET, capabilities: { langgraph: true, recommendations: false } }).lab.map((item) => item.to);
    expect(on).toContain("/langgraph-analysis");
    expect(isMarketBlockedRoute("/langgraph-analysis", US_MARKET)).toBe(true);
  });
});
