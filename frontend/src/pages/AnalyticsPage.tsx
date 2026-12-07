import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { VolatilityCard } from "../components/analytics/VolatilityCard";
import { DrawdownChart } from "../components/analytics/DrawdownChart";
import { CorrelationMatrix } from "../components/analytics/CorrelationMatrix";
import { useCorrelation, useDrawdown, useVolatility } from "../hooks/useAnalytics";

function parsePrices(input: string): number[] {
  return input
    .split(",")
    .map((value) => Number(value.trim()))
    .filter((value) => !Number.isNaN(value));
}

function parseReturnsBySymbol(input: string): Record<string, number[]> {
  const returns: Record<string, number[]> = {};
  for (const line of input.split("\n")) {
    const [symbol, values] = line.split(":");
    if (!symbol || !values) continue;
    returns[symbol.trim()] = parsePrices(values);
  }
  return returns;
}

export function AnalyticsPage() {
  const [priceInput, setPriceInput] = useState("100, 102, 101, 98, 105, 110, 107");
  const volatility = useVolatility();
  const drawdown = useDrawdown();

  const [correlationInput, setCorrelationInput] = useState(
    "AAPL: 0.01, 0.02, -0.01, 0.03\nMSFT: 0.02, 0.01, -0.02, 0.04",
  );
  const correlation = useCorrelation();

  async function handleCompute() {
    const prices = parsePrices(priceInput);
    await Promise.all([volatility.compute(prices), drawdown.compute(prices)]);
  }

  async function handleCorrelation() {
    await correlation.compute(parseReturnsBySymbol(correlationInput));
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Analytics</h1>
      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700" role="status">
        Lab calculator for pasted price or return series. It is <strong>not</strong> wired to your holdings —
        use Holdings and Benchmark Comparison for book-level results. Descriptive only — not investment advice.
      </div>

      <Card title="Price Series">
        <textarea
          className="w-full rounded-lg border border-slate-300 p-3 text-sm"
          rows={2}
          value={priceInput}
          onChange={(e) => setPriceInput(e.target.value)}
        />
        <div className="mt-3 flex items-center gap-3">
          <Button onClick={handleCompute} disabled={volatility.loading || drawdown.loading}>
            Compute Volatility & Drawdown
          </Button>
        </div>
        {volatility.error && <ErrorBanner message={volatility.error.message} />}
        {drawdown.error && <ErrorBanner message={drawdown.error.message} />}
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <VolatilityCard result={volatility.data} />
        <Card title="Max Drawdown">
          <p className="text-2xl font-semibold text-slate-900">
            {drawdown.data ? `${(drawdown.data.max_drawdown * 100).toFixed(2)}%` : "—"}
          </p>
        </Card>
      </div>

      <Card title="Drawdown Series">
        <DrawdownChart series={drawdown.data?.drawdown_series ?? []} />
      </Card>

      <Card title="Correlation Matrix">
        <textarea
          className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={4}
          value={correlationInput}
          onChange={(e) => setCorrelationInput(e.target.value)}
        />
        <div className="mt-3 flex items-center gap-3">
          <Button onClick={handleCorrelation} disabled={correlation.loading}>
            Compute Correlation
          </Button>
        </div>
        {correlation.error && <ErrorBanner message={correlation.error.message} />}
        <div className="mt-4">
          <CorrelationMatrix result={correlation.data} />
        </div>
      </Card>
    </div>
  );
}
