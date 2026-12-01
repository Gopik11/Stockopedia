import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { authApi } from "../../api/auth";
import { useAuth } from "../../auth/useAuth";
import { AccountPage } from "../../pages/AccountPage";
import { PlatformPage } from "../../pages/PlatformPage";
import { SetPasswordPage } from "../../pages/SetPasswordPage";

vi.mock("../../auth/useAuth");
vi.mock("../../api/auth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/auth")>();
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      inspectPasswordToken: vi.fn(),
      completePasswordToken: vi.fn(),
      changePassword: vi.fn(),
    },
  };
});

const addStaff = vi.fn();
const setPlatformRole = vi.fn();
const issuePasswordLink = vi.fn();
vi.mock("../../api/platform", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/platform")>();
  return {
    ...actual,
    platformApi: {
      listOrgs: () => Promise.resolve([]),
      listPlans: () => Promise.resolve([]),
      listUsers: () =>
        Promise.resolve([
          { id: "u-root", email: "root@example.com", is_platform_admin: true, platform_role: "superadmin", disabled_at: null, last_org_id: null, created_at: "2026-11-01T00:00:00Z" },
          { id: "u-cust", email: "customer@example.com", is_platform_admin: false, platform_role: null, disabled_at: null, last_org_id: null, created_at: "2026-11-02T00:00:00Z" },
        ]),
      listAudit: () => Promise.resolve([]),
      getOpsReport: () => Promise.resolve(null),
      addStaff: (...args: unknown[]) => addStaff(...args),
      setPlatformRole: (...args: unknown[]) => setPlatformRole(...args),
      issuePasswordLink: (...args: unknown[]) => issuePasswordLink(...args),
    },
  };
});
vi.mock("../../components/platform/StockSignalsRunCard", () => ({ StockSignalsRunCard: () => null }));
vi.mock("../../components/platform/HiddenGemsRunCard", () => ({ HiddenGemsRunCard: () => null }));

function mockAuth(platformRole: string | null, extra: Record<string, unknown> = {}) {
  vi.mocked(useAuth).mockReturnValue({
    accessToken: "t", refreshToken: "this-device-refresh", entitlements: null, org: null, login: vi.fn(), register: vi.fn(),
    logout: vi.fn(), refreshAccessToken: vi.fn(), switchOrg: vi.fn(), isAuthenticated: () => true,
    currentUser: { id: "u-root", email: "root@example.com", is_platform_admin: platformRole !== null, platform_role: platformRole },
    ...extra,
  } as unknown as ReturnType<typeof useAuth>);
}

afterEach(() => {
  vi.clearAllMocks();
  window.location.hash = "";
});

describe("Set password page", () => {
  it("reads the token from the #fragment, strips it, and sets the password", async () => {
    window.history.replaceState(null, "", "/set-password#token=abcdefghijklmnopqrstuvwxyz0123");
    vi.mocked(authApi.inspectPasswordToken).mockResolvedValue({ email: "ops@example.com", purpose: "setup", expires_at: "2026-11-20T00:00:00Z" });
    vi.mocked(authApi.completePasswordToken).mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<MemoryRouter><SetPasswordPage /></MemoryRouter>);

    expect(await screen.findByText("ops@example.com")).toBeInTheDocument();
    expect(window.location.hash).toBe("");
    await user.type(screen.getByPlaceholderText("New password"), "NewStaff123");
    await user.type(screen.getByPlaceholderText("Confirm password"), "NewStaff123");
    await user.click(screen.getByRole("button", { name: "Set password" }));

    expect(authApi.completePasswordToken).toHaveBeenCalledWith("abcdefghijklmnopqrstuvwxyz0123", "NewStaff123");
    expect(await screen.findByText(/Your password is set/)).toBeInTheDocument();
  });

  it("explains a bad link", async () => {
    window.history.replaceState(null, "", "/set-password");
    render(<MemoryRouter><SetPasswordPage /></MemoryRouter>);
    expect(await screen.findByText(/missing its token/)).toBeInTheDocument();
    expect(authApi.inspectPasswordToken).not.toHaveBeenCalled();
  });
});

describe("Account page", () => {
  it("changes the password and keeps this device signed in", async () => {
    mockAuth(null);
    vi.mocked(authApi.changePassword).mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<MemoryRouter><AccountPage /></MemoryRouter>);

    // Password fields are hidden until the user expands the form
    await user.click(screen.getByRole("button", { name: "Change password" }));
    await user.type(screen.getByPlaceholderText("Current password"), "OldPass123");
    await user.type(screen.getByPlaceholderText("New password"), "NewPass123");
    await user.type(screen.getByPlaceholderText("Confirm new password"), "NewPass123");
    await user.click(screen.getByRole("button", { name: "Change password" }));

    await waitFor(() =>
      expect(authApi.changePassword).toHaveBeenCalledWith({
        current_password: "OldPass123",
        new_password: "NewPass123",
        refresh_token: "this-device-refresh",
      }),
    );
    // Form collapses after success; confirm the expand control is back
    expect(await screen.findByRole("button", { name: "Change password" })).toBeInTheDocument();
  });
});

describe("Platform console staff management", () => {
  it("adds a staff member and shows their one-time setup link once", async () => {
    mockAuth("superadmin");
    addStaff.mockResolvedValue({
      user: { id: "u-new", email: "ops@example.com", is_platform_admin: true, platform_role: "billing_ops", disabled_at: null, last_org_id: null, created_at: "2026-11-17T00:00:00Z" },
      setup_link: { token: "tok123tok123tok123tok123", purpose: "setup", expires_at: "2026-11-20T00:00:00Z" },
    });
    const user = userEvent.setup();
    render(<MemoryRouter><PlatformPage /></MemoryRouter>);

    await user.type(await screen.findByPlaceholderText("Staff email"), "ops@example.com");
    await user.click(screen.getByRole("button", { name: "Add staff member" }));

    await waitFor(() => expect(addStaff).toHaveBeenCalledWith("ops@example.com", "billing_ops"));
    expect(await screen.findByDisplayValue(`${window.location.origin}/set-password#token=tok123tok123tok123tok123`)).toBeInTheDocument();
    expect(screen.getByText(/shown only now/)).toBeInTheDocument();
  });

  it("changes roles and issues password links, but never on the admin's own row", async () => {
    mockAuth("superadmin");
    setPlatformRole.mockResolvedValue({ id: "u-cust", email: "customer@example.com", is_platform_admin: true, platform_role: "billing_ops", disabled_at: null, last_org_id: null, created_at: "2026-11-02T00:00:00Z" });
    issuePasswordLink.mockResolvedValue({ token: "resettokenresettoken12", purpose: "reset", expires_at: "2026-11-18T00:00:00Z" });
    const user = userEvent.setup();
    render(<MemoryRouter><PlatformPage /></MemoryRouter>);

    const select = await screen.findByLabelText("Platform role for customer@example.com");
    expect(screen.queryByLabelText("Platform role for root@example.com")).toBeNull();
    await user.selectOptions(select, "billing_ops");
    await waitFor(() => expect(setPlatformRole).toHaveBeenCalledWith("u-cust", "billing_ops"));

    const linkButtons = screen.getAllByRole("button", { name: "Password link" });
    await user.click(linkButtons[1]);
    await waitFor(() => expect(issuePasswordLink).toHaveBeenCalledWith("u-cust"));
    expect(await screen.findByText(/One-time reset link for customer@example.com/)).toBeInTheDocument();
  });

  it("hides staff controls from billing ops", async () => {
    mockAuth("billing_ops");
    render(<MemoryRouter><PlatformPage /></MemoryRouter>);
    await screen.findByText("customer@example.com");
    expect(screen.queryByRole("button", { name: "Add staff member" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Password link" })).toBeNull();
    expect(screen.queryByLabelText(/Platform role for/)).toBeNull();
  });
});
