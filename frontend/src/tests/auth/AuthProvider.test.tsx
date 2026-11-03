import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../auth/AuthProvider";
import { useAuth } from "../../auth/useAuth";
import { authApi } from "../../api/auth";
import { ApiError } from "../../api/client";

vi.mock("../../api/auth", () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
    refresh: vi.fn(),
    me: vi.fn(),
    logout: vi.fn().mockResolvedValue(undefined),
  },
}));

function TestConsumer() {
  const { currentUser, isAuthenticated, login, register, logout, refreshAccessToken } = useAuth();
  return (
    <div>
      <span data-testid="authenticated">{String(isAuthenticated())}</span>
      <span data-testid="email">{currentUser?.email ?? "none"}</span>
      <button onClick={() => login("a@b.com", "pass1234")}>login</button>
      <button onClick={() => register("a@b.com", "pass1234")}>register</button>
      <button onClick={() => logout()}>logout</button>
      <button onClick={() => refreshAccessToken()}>refresh</button>
    </div>
  );
}

describe("AuthProvider", () => {
  afterEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("starts unauthenticated with no stored auth", () => {
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );
    expect(screen.getByTestId("authenticated").textContent).toBe("false");
  });

  it("login stores tokens and fetches the current user", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      access_token: "at1",
      refresh_token: "rt1",
      token_type: "bearer",
      org: null,
      entitlements: null,
    });
    vi.mocked(authApi.me).mockResolvedValue({
      id: "user-1",
      email: "a@b.com",
      created_at: "2026-01-01T00:00:00Z",
      org: null,
      entitlements: null,
      is_platform_admin: false,
      platform_role: null,
    });

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await act(async () => {
      screen.getByText("login").click();
    });

    expect(screen.getByTestId("authenticated").textContent).toBe("true");
    expect(screen.getByTestId("email").textContent).toBe("a@b.com");
    expect(JSON.parse(localStorage.getItem("stocknova.auth")!).access_token).toBe("at1");
  });

  it("register stores tokens and the returned user immediately", async () => {
    vi.mocked(authApi.register).mockResolvedValue({
      user: { id: "user-2", email: "new@b.com", created_at: "2026-01-01T00:00:00Z" },
      access_token: "at2",
      refresh_token: "rt2",
      token_type: "bearer",
      org: null,
      entitlements: null,
    });

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await act(async () => {
      screen.getByText("register").click();
    });

    expect(screen.getByTestId("email").textContent).toBe("new@b.com");
  });

  it("logout clears state and storage", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      access_token: "at1",
      refresh_token: "rt1",
      token_type: "bearer",
      org: null,
      entitlements: null,
    });
    vi.mocked(authApi.me).mockResolvedValue({
      id: "user-1",
      email: "a@b.com",
      created_at: "2026-01-01T00:00:00Z",
      org: null,
      entitlements: null,
      is_platform_admin: false,
      platform_role: null,
    });

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await act(async () => {
      screen.getByText("login").click();
    });
    await act(async () => {
      screen.getByText("logout").click();
    });

    expect(screen.getByTestId("authenticated").textContent).toBe("false");
    expect(localStorage.getItem("stocknova.auth")).toBeNull();
  });

  it("refreshAccessToken updates the stored access token", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({ access_token: "old", refresh_token: "rt1", user: { id: "1", email: "a@b.com" } }),
    );
    vi.mocked(authApi.refresh).mockResolvedValue({
      access_token: "new",
      refresh_token: "rt2",
      token_type: "bearer",
      org: null,
      entitlements: null,
    });

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await act(async () => {
      screen.getByText("refresh").click();
    });

    const stored = JSON.parse(localStorage.getItem("stocknova.auth")!);
    expect(stored.access_token).toBe("new");
    // The backend rotates the refresh token on every call — the old "rt1"
    // must not survive in storage, or the next refresh would replay a
    // used token and the backend would sign the whole session out.
    expect(stored.refresh_token).toBe("rt2");
  });

  it("re-checks a saved session on load and drops a workspace the token cannot use", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({
        access_token: "at-platform",
        refresh_token: "rt",
        user: { id: "admin", email: "gk@example.com" },
        org: { id: "stale-org", name: "Old trial", slug: "old" },
        entitlements: { edition: "mini", access: true },
      }),
    );
    vi.mocked(authApi.me).mockResolvedValue({
      id: "admin",
      email: "gk@example.com",
      created_at: "2026-01-01T00:00:00Z",
      org: null,
      entitlements: null,
      is_platform_admin: true,
      platform_role: "superadmin",
    });

    function OrgConsumer() {
      const { org, currentUser } = useAuth();
      return (
        <div>
          <span data-testid="org">{org?.id ?? "none"}</span>
          <span data-testid="admin">{String(Boolean(currentUser?.is_platform_admin))}</span>
        </div>
      );
    }

    render(
      <AuthProvider>
        <OrgConsumer />
      </AuthProvider>,
    );
    expect(screen.getByTestId("org").textContent).toBe("stale-org");
    await act(async () => {});

    expect(authApi.me).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("org").textContent).toBe("none");
    expect(screen.getByTestId("admin").textContent).toBe("true");
    expect(JSON.parse(localStorage.getItem("stocknova.auth")!).org).toBeNull();
  });

  it("signs out on load when the server no longer accepts the saved session", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({ access_token: "dead", refresh_token: "dead-rt", user: { id: "1", email: "a@b.com" } }),
    );
    vi.mocked(authApi.me).mockRejectedValue(new ApiError(401, "Refresh token has expired"));

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );
    await act(async () => {});

    expect(screen.getByTestId("authenticated").textContent).toBe("false");
    expect(localStorage.getItem("stocknova.auth")).toBeNull();
  });

  it("does not call /auth/me when nothing is saved", () => {
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );
    expect(authApi.me).not.toHaveBeenCalled();
  });
});
