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
vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({ accounts: [], loading: false, error: null, refresh: vi.fn() }),
  usePositionsSummary: () => ({
    summary: { positions: [], total_invested: 0, total_market_value: 0 },
    loading: false,
    error: null,
    refresh: vi.fn(),
  }),
}));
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
    render(
      <MemoryRouter>
        <LiveRiskMonitorPage />
      </MemoryRouter>,
    );
    expect(screen.getByText(/NSE:RELIANCE, NSE:TCS, NSE:HDFCBANK, NSE:INFY/)).toBeInTheDocument();
    expect(screen.getByText(/9:15–15:30 IST/)).toBeInTheDocument();
    expect(screen.queryByText(/AAPL/)).toBeNull();
  });

  it("prefills Indian samples and keeps exchange prefixes when parsing", async () => {
    render(
      <MemoryRouter>
        <AttributionPage />
      </MemoryRouter>,
    );
    expect(screen.queryByDisplayValue(/AAPL/)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Compute Attribution/ }));
    expect(computeMock).toHaveBeenCalledWith({
      start_prices: { "NSE:TCS": 3400, "NSE:HDFCBANK": 1600 },
      end_prices: { "NSE:TCS": 3550, "NSE:HDFCBANK": 1560 },
      start_weights: { "NSE:TCS": 60, "NSE:HDFCBANK": 40 },
      sectors: { "NSE:TCS": "Information Technology", "NSE:HDFCBANK": "Financial Services" },
      benchmark_return: 0,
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

describe("India trade entry and import", () => {
  beforeEach(() => setActiveMarket(IN_MARKET));
  afterEach(() => setActiveMarket(US_MARKET));

  it("records exchange, company, sector and broker with a trade", async () => {
    const { TradeForm, toCreateTradeInput } = await import("../../components/portfolio/TradeForm");
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<TradeForm accountId={3} onSubmit={onSubmit} />);

    await user.type(screen.getByPlaceholderText(/Symbol/), "reliance");
    await user.selectOptions(screen.getByLabelText("Exchange"), "BSE");
    await user.type(screen.getByPlaceholderText("Quantity"), "10");
    await user.type(screen.getByPlaceholderText("Price"), "1250.5");
    await user.click(screen.getByRole("button", { name: /Company, sector, broker/ }));
    await user.type(screen.getByPlaceholderText("Company name"), "Reliance Industries Ltd");
    await user.type(screen.getByPlaceholderText("Sector"), "Energy");
    await user.type(screen.getByPlaceholderText("Broker"), "Zerodha");
    await user.click(screen.getByRole("button", { name: /record trade/i }));

    const values = onSubmit.mock.calls[0][0];
    expect(toCreateTradeInput(values)).toMatchObject({
      account_id: 3, symbol: "RELIANCE", exchange: "BSE", company_name: "Reliance Industries Ltd",
      sector: "Energy", broker: "Zerodha", quantity: 10, price: 1250.5,
    });
  });

  it("explains the broker-style import columns", async () => {
    const { CsvUploadForm } = await import("../../components/portfolio/CsvUploadForm");
    render(<CsvUploadForm onUpload={vi.fn()} />);
    expect(
      screen.getByText(/Transaction_Date, Transaction_Type, Stock_Symbol, Company_Name, Sector, Quantity, Price_INR, Exchange, Broker, Account/),
    ).toBeInTheDocument();
  });
});
