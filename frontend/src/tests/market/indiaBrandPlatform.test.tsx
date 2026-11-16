import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAuth } from "../../auth/useAuth";
import { PublicLayout } from "../../components/layout/PublicLayout";
import { Topbar } from "../../components/layout/Topbar";
import { setActiveMarket } from "../../market/format";
import { US_MARKET, type MarketProfile } from "../../market/types";
import { PlatformPage } from "../../pages/PlatformPage";

const IN_MARKET: MarketProfile = {
  ...US_MARKET,
  code: "IN",
  brand_name: "StockNova India",
  currency: "INR",
  locale: "en-IN",
  features: { research: false, broker_import: false, mutual_funds: false, cas_import: false },
};

vi.mock("../../market/MarketProvider", () => ({ useMarket: () => IN_MARKET }));
vi.mock("../../auth/useAuth");

const provisionOrg = vi.fn();
vi.mock("../../api/platform", () => ({
  platformApi: {
    listOrgs: () => Promise.resolve([]),
    listPlans: () =>
      Promise.resolve([
        { code: "mini", name: "Mini", edition: "mini", price_cents: 4900, currency: "usd", interval: "month", trial_days: 14, seat_limit: 3, features: {} },
        { code: "enterprise", name: "Enterprise", edition: "enterprise", price_cents: 249000, currency: "usd", interval: "month", trial_days: 14, seat_limit: 25, features: {} },
      ]),
    listUsers: () => Promise.resolve([]),
    listAudit: () => Promise.resolve([]),
    getOpsReport: () => Promise.resolve(null),
    provisionOrg: (payload: unknown) => provisionOrg(payload),
  },
}));
vi.mock("../../components/platform/StockSignalsRunCard", () => ({ StockSignalsRunCard: () => <div>Stock Signals run</div> }));
vi.mock("../../components/platform/HiddenGemsRunCard", () => ({ HiddenGemsRunCard: () => <div>Hidden Gems run</div> }));

function mockAuth(overrides: Record<string, unknown>) {
  vi.mocked(useAuth).mockReturnValue({
    accessToken: "t", refreshToken: "r", entitlements: null, login: vi.fn(), register: vi.fn(), logout: vi.fn(),
    refreshAccessToken: vi.fn(), switchOrg: vi.fn(), isAuthenticated: () => true,
    currentUser: { id: "u1", email: "admin1@stocknova.com", is_platform_admin: true, platform_role: "superadmin" },
    org: { id: "o1", name: "Admin", slug: "admin" },
    ...overrides,
  } as unknown as ReturnType<typeof useAuth>);
}

describe("India brand and the Platform console", () => {
  beforeEach(() => setActiveMarket(IN_MARKET));
  afterEach(() => {
    setActiveMarket(US_MARKET);
    vi.clearAllMocks();
  });

  it("brands the public pages with the market's name", () => {
    render(
      <MemoryRouter>
        <PublicLayout />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "StockNova India" })).toBeInTheDocument();
    expect(screen.getByText(/StockNova India\. Not investment advice/)).toBeInTheDocument();
  });

  it("gives platform admins a link to the console, and back from it", () => {
    mockAuth({});
    const { unmount } = render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Topbar />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Platform console" })).toHaveAttribute("href", "/platform");
    unmount();

    render(
      <MemoryRouter initialEntries={["/platform"]}>
        <Topbar />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: /Back to workspace/ })).toHaveAttribute("href", "/dashboard");
  });

  it("shows no console link to ordinary users", () => {
    mockAuth({ currentUser: { id: "u2", email: "user@example.com", is_platform_admin: false } });
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Topbar />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("link", { name: "Platform console" })).toBeNull();
  });

  it("creates an Enterprise organisation and hides research run cards on India", async () => {
    mockAuth({});
    provisionOrg.mockResolvedValue({ id: "o9", name: "Acme Capital", slug: "acme-capital", status: "active", plan_code: "enterprise", subscription_status: "active", created_at: "2026-11-06T00:00:00Z" });
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <PlatformPage />
      </MemoryRouter>,
    );

    await user.type(await screen.findByPlaceholderText("Organisation name"), "Acme Capital");
    expect(screen.getByLabelText("Plan")).toHaveValue("enterprise");
    await user.type(screen.getByPlaceholderText(/Owner email/), "gopi.k@live.com");
    await user.type(screen.getByPlaceholderText(/Seats/), "10");
    await user.click(screen.getByRole("button", { name: "Create organisation" }));

    await waitFor(() =>
      expect(provisionOrg).toHaveBeenCalledWith({
        name: "Acme Capital", plan_code: "enterprise", status: "active", owner_email: "gopi.k@live.com",
        seats: 10, account_limit: undefined,
      }),
    );
    expect(await screen.findByText(/Created “Acme Capital”/)).toBeInTheDocument();
    expect(screen.queryByText("Stock Signals run")).toBeNull();
    expect(screen.queryByText("Hidden Gems run")).toBeNull();
  });
});
