import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { AlertsHealthPage } from "../../pages/AlertsHealthPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  usePositions: () => ({ positions: [], loading: false, error: null, refetch: vi.fn() }),
}));

const checkMock = vi.fn().mockResolvedValue({ health_score: 100, alerts: [] });
const runNowMock = vi.fn().mockResolvedValue({
  new_alerts: [{ type: "concentration", severity: "warning", message: "AAA is 40.0% of the portfolio (threshold 25%)" }],
});

vi.mock("../../hooks/useAlerts", () => ({
  useHealthCheck: () => ({ data: null, loading: false, error: null, check: checkMock }),
  useRunAlertNotifications: () => {
    const [data, setData] = useState<Awaited<ReturnType<typeof runNowMock>> | null>(null);
    return {
      data,
      loading: false,
      error: null,
      runNow: async () => {
        const result = await runNowMock();
        setData(result);
        return result;
      },
    };
  },
}));

describe("AlertsHealthPage", () => {
  it("renders the real alert delivery section and triggers a check", async () => {
    const user = userEvent.setup();
    render(<AlertsHealthPage />);

    expect(screen.getByText("Real Alert Delivery")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /check & email real alerts now/i }));
    expect(runNowMock).toHaveBeenCalled();
  });

  it("renders newly found alerts after a real check", async () => {
    const user = userEvent.setup();
    render(<AlertsHealthPage />);

    await user.click(screen.getByRole("button", { name: /check & email real alerts now/i }));

    expect(await screen.findByText(/1 new alert\(s\) found/)).toBeInTheDocument();
    expect(screen.getByText(/AAA is 40.0% of the portfolio/)).toBeInTheDocument();
  });
});
