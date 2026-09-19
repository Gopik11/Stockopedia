import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataValidationPage } from "../../pages/DataValidationPage";

const tickers = [
  {
    symbol: "AAPL",
    row_count: 250,
    earliest_date: "2025-09-17",
    latest_date: "2026-09-16",
    missing_days: [],
    missing_day_count: 0,
    errors: [],
    is_valid: true,
  },
  {
    symbol: "BTC-USD",
    row_count: 100,
    earliest_date: "2026-06-01",
    latest_date: "2026-09-16",
    missing_days: ["2026-07-04"],
    missing_day_count: 1,
    errors: ["Row for 2026-07-05 has a negative close price: -1.0."],
    is_valid: false,
  },
];

vi.mock("../../hooks/useLiveData", () => ({
  useLiveData: () => ({
    tickers,
    loading: false,
    runningIngestion: false,
    error: null,
    runIngestion: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("DataValidationPage", () => {
  it("renders ingestion status, missing days, and validation errors per ticker", () => {
    render(<DataValidationPage />);

    expect(screen.getByText("Data Validation")).toBeInTheDocument();
    expect(screen.getByText("Ingestion Status Per Ticker")).toBeInTheDocument();
    expect(screen.getByText("Validation Errors")).toBeInTheDocument();
    expect(screen.getByText("Missing Days Detail")).toBeInTheDocument();

    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getAllByText("BTC-USD").length).toBeGreaterThan(0);
    expect(screen.getByText("Valid")).toBeInTheDocument();
    expect(screen.getByText("Issues Found")).toBeInTheDocument();
    expect(screen.getByText(/negative close price/)).toBeInTheDocument();
    expect(screen.getByText("2026-07-04")).toBeInTheDocument();

    expect(screen.getByText("350")).toBeInTheDocument(); // total rows: 250 + 100
  });

  it("shows a Run Ingestion button", () => {
    render(<DataValidationPage />);

    expect(screen.getByRole("button", { name: /run ingestion/i })).toBeInTheDocument();
  });
});
