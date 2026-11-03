import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest, ApiError } from "../../api/client";

describe("apiRequest", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("returns parsed JSON on success", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: 1 }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiRequest<{ id: number }>("/portfolio/accounts/1");
    expect(result).toEqual({ id: 1 });
  });

  it("attaches a stored access token as a bearer header", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({ access_token: "abc123", refresh_token: "refresh123", user: null }),
    );
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    await apiRequest("/portfolio/accounts");

    const [, init] = fetchMock.mock.calls[0];
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer abc123");
  });

  it("throws an ApiError with the backend detail message on failure", async () => {
    const fetchMock = vi.fn().mockImplementation(async () =>
      new Response(JSON.stringify({ detail: "Account 1 not found" }), { status: 404 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const error = await apiRequest("/portfolio/accounts/1").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toBe("Account 1 not found");
  });

  it("extracts a readable message from a FastAPI validation-error array, not [object Object]", async () => {
    const fetchMock = vi.fn().mockImplementation(async () =>
      new Response(
        JSON.stringify({
          detail: [
            {
              type: "value_error",
              loc: ["body", "password"],
              msg: "Value error, Password must contain at least one digit",
            },
          ],
        }),
        { status: 422 },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const error = await apiRequest("/auth/register").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toBe("Password must contain at least one digit");
  });

  it("joins multiple validation errors and falls back to statusText for an unrecognized detail shape", async () => {
    const multiError = vi.fn().mockImplementation(async () =>
      new Response(
        JSON.stringify({
          detail: [{ msg: "Value error, Too short" }, { msg: "Value error, Missing a digit" }],
        }),
        { status: 422 },
      ),
    );
    vi.stubGlobal("fetch", multiError);
    const error1 = await apiRequest("/auth/register").catch((e) => e);
    expect((error1 as ApiError).message).toBe("Too short Missing a digit");

    vi.unstubAllGlobals();
    const emptyDetail = vi.fn().mockImplementation(async () => new Response(JSON.stringify({ detail: [] }), { status: 422, statusText: "Unprocessable Entity" }));
    vi.stubGlobal("fetch", emptyDetail);
    const error2 = await apiRequest("/auth/register").catch((e) => e);
    expect((error2 as ApiError).message).toBe("Unprocessable Entity");
  });

  it("refreshes the access token and retries once on a 401", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({ access_token: "expired-token", refresh_token: "valid-refresh", user: null }),
    );

    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => new Response(JSON.stringify({ detail: "expired" }), { status: 401 }))
      .mockImplementationOnce(
        async () => new Response(JSON.stringify({ access_token: "new-token" }), { status: 200 }),
      )
      .mockImplementationOnce(async () => new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiRequest<{ ok: boolean }>("/portfolio/accounts");

    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);

    const [refreshUrl] = fetchMock.mock.calls[1];
    expect(String(refreshUrl)).toContain("/auth/refresh");

    const [, retryInit] = fetchMock.mock.calls[2];
    expect((retryInit.headers as Record<string, string>).Authorization).toBe("Bearer new-token");

    const stored = JSON.parse(localStorage.getItem("stocknova.auth")!);
    expect(stored.access_token).toBe("new-token");
  });

  it("stores the workspace and entitlements returned with refreshed tokens", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({
        access_token: "expired-token",
        refresh_token: "valid-refresh",
        user: { id: "u1", email: "a@b.com" },
        org: { id: "old-org", name: "Old", slug: "old" },
        entitlements: { edition: "mini", access: true },
      }),
    );
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => new Response(JSON.stringify({ detail: "expired" }), { status: 401 }))
      .mockImplementationOnce(
        async () =>
          new Response(
            JSON.stringify({ access_token: "new-token", refresh_token: "new-refresh", org: null, entitlements: null }),
            { status: 200 },
          ),
      )
      .mockImplementationOnce(async () => new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    await apiRequest("/portfolio/accounts");

    const stored = JSON.parse(localStorage.getItem("stocknova.auth")!);
    expect(stored.refresh_token).toBe("new-refresh");
    expect(stored.org).toBeNull();
    expect(stored.entitlements).toBeNull();
    expect(stored.user).toEqual({ id: "u1", email: "a@b.com" });
  });

  it("clears stored auth when the refresh token itself is rejected", async () => {
    localStorage.setItem(
      "stocknova.auth",
      JSON.stringify({
        access_token: "expired-token",
        refresh_token: "expired-refresh",
        user: { id: "1", email: "a@b.com" },
      }),
    );

    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => new Response(JSON.stringify({ detail: "expired" }), { status: 401 }))
      .mockImplementationOnce(
        async () => new Response(JSON.stringify({ detail: "invalid refresh" }), { status: 401 }),
      );
    vi.stubGlobal("fetch", fetchMock);

    const error = await apiRequest("/portfolio/accounts").catch((e) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(localStorage.getItem("stocknova.auth")).toBeNull();
  });
});
