import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAccounts } from "../../hooks/usePortfolio";
import { portfolioApi } from "../../api/portfolio";

vi.mock("../../api/portfolio", () => ({
  portfolioApi: {
    listAccounts: vi.fn(),
  },
}));

describe("useAccounts", () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("loads accounts on mount", async () => {
    vi.mocked(portfolioApi.listAccounts).mockResolvedValue([
      {
        id: 1,
        org_id: "org-1",
        name: "Main",
        broker: null,
        base_currency: "USD",
        registration_type: "taxable",
        lot_method: "fifo",
        created_at: "2026-01-01T00:00:00Z",
      },
    ]);

    const { result } = renderHook(() => useAccounts());

    expect(result.current.loading).toBe(true);

    await waitFor(() => expect(result.current.loading).toBe(false));

    expect(result.current.accounts).toHaveLength(1);
    expect(result.current.accounts[0].name).toBe("Main");
  });

  it("surfaces an error when the request fails", async () => {
    vi.mocked(portfolioApi.listAccounts).mockRejectedValue(new Error("network down"));

    const { result } = renderHook(() => useAccounts());

    await waitFor(() => expect(result.current.loading).toBe(false));

    expect(result.current.error?.message).toBe("network down");
    expect(result.current.accounts).toEqual([]);
  });
});
