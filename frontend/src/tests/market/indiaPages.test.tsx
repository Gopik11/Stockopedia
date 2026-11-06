import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CreateAccountForm } from "../../components/portfolio/CreateAccountForm";
import { setActiveMarket } from "../../market/format";
import { US_MARKET, type MarketProfile } from "../../market/types";
import { AttributionPage } from "../../pages/AttributionPage";
import { LiveRiskMonitorPage } from "../../pages/LiveRiskMonitorPage";
import { PricingPage } from "../../pages/PricingPage";

const IN_MARKET: MarketProfile = {
  ...US_MARKET,
  code: "IN",
  brand_name: "StockNova India",
  currency: "INR",
  locale: "en-IN",
  fiscal_year_start_month: 4,
  tax_regime: "IN",
  features: { research: false, broker_import: false, mutual_funds: false, cas_import: false },
};

vi.mock("../../market/MarketProvider", () => ({ useMarket: () => IN_MARKET }));

const computeMock = vi.fn();
vi.mock("../../hooks/useAttribution", () => ({
  useAttribution: () => ({ data: null, loading: false, error: null, compute: computeMock }),
}));
vi.mock("../../hooks/useRiskStream", () => ({ useRiskStream: () => ({ events: [], connected: true, error: null }) }));
vi.mock("../../api/billing", () => ({
  billingApi: {
    listPublicPlans: () =>
      Promise.resolve([
        {
          code: "enterprise", name: "Enterprise", edition: "enterprise", price_cents: 0, currency: "inr",
          interval: "month", trial_days: 0, seat_limit: null,
          features: { labs: true, broker_import: true, weekly_pdf: true },
        },
      ]),
  },
}));

describe("India copy on shared pages", () => {
  beforeEach(() => setActiveMarket(IN_MARKET));
  afterEach(() => {
    setActiveMarket(US_MARKET);
    vi.clearAllMocks();
  });

  it("offers Indian account types instead of IRA/401(k)", () => {
    render(<CreateAccountForm onCreate={vi.fn()} />);
    const options = screen.getAllByRole("option").map((o) => o.textContent);
    expect(options).toEqual(["Individual", "Joint", "HUF", "NRI (NRE)", "NRI (NRO)", "Other"]);
    expect(screen.getByPlaceholderText(/Family demat/)).toBeInTheDocument();
  });

  it("names the NSE basket and Indian hours on the Risk Monitor", () => {
    render(<LiveRiskMonitorPage />);
    expect(screen.getByText(/NSE:RELIANCE, NSE:TCS, NSE:HDFCBANK, NSE:INFY/)).toBeInTheDocument();
    expect(screen.getByText(/9:15–15:30 IST/)).toBeInTheDocument();
    expect(screen.queryByText(/AAPL/)).toBeNull();
  });

  it("prefills Indian samples and keeps exchange prefixes when parsing", async () => {
    render(<AttributionPage />);
    expect(screen.queryByDisplayValue(/AAPL/)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Compute Attribution/ }));
    expect(computeMock).toHaveBeenCalledWith({
      start_prices: { "NSE:TCS": 3400, "NSE:HDFCBANK": 1600 },
      end_prices: { "NSE:TCS": 3550, "NSE:HDFCBANK": 1560 },
      start_weights: { "NSE:TCS": 60, "NSE:HDFCBANK": 40 },
      sectors: { "NSE:TCS": "Information Technology", "NSE:HDFCBANK": "Financial Services" },
    });
  });

  it("describes Indian capital gains tooling and hides features India can't offer", async () => {
    render(
      <MemoryRouter>
        <PricingPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/STCG\/LTCG classification by financial year/)).toBeInTheDocument();
    expect(screen.queryByText(/1099|wash-sale|IRA/)).toBeNull();
    expect(screen.queryByText("Broker sync")).toBeNull();
    expect(screen.queryByText(/ML signals/)).toBeNull();
    expect(screen.getByText(/scenario and predictive risk suite/)).toBeInTheDocument();
  });
});
