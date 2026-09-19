import { useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { CorrelationMatrix } from "../components/analytics/CorrelationMatrix";
import { FactorExposureChart } from "../components/factors/FactorExposureChart";
import { FactorTable } from "../components/factors/FactorTable";
import { useAccounts, usePositions } from "../hooks/usePortfolio";
import { useFactorExposure } from "../hooks/useFactors";

function parseReturnsBySymbol(input: string): Record<string, number[]> {
  const returns: Record<string, number[]> = {};
  for (const line of input.split("\n")) {
    const [symbol, values] = line.split(":");
    if (!symbol || !values) continue;
    returns[symbol.trim()] = values
      .split(",")
      .map((v) => Number(v.trim()))
      .filter((v) => !Number.isNaN(v));
  }
  return returns;
}

function formatWeights(weights: Record<string, number>): string {
  return Object.entries(weights)
    .map(([symbol, weight]) => `${symbol}: ${weight.toFixed(2)}`)
    .join("\n");
}

function parseWeights(input: string): Record<string, number> {
  const weights: Record<string, number> = {};
  for (const line of input.split("\n")) {
    const [symbol, value] = line.split(":");
    if (!symbol || value === undefined) continue;
    const parsed = Number(value.trim());
    if (!Number.isNaN(parsed)) weights[symbol.trim()] = parsed;
  }
  return weights;
}

export function FactorModelPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { positions } = usePositions(accountId ?? undefined);

  const [returnsInput, setReturnsInput] = useState(
    "AAPL: 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01\nMSFT: 0.005, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02",
  );
  const [weightsInput, setWeightsInput] = useState("AAPL: 60\nMSFT: 40");

  const { data, loading, error, compute } = useFactorExposure();

  function loadWeightsFromPositions() {
    const weights = Object.fromEntries(
      positions.map((position) => [position.instrument.symbol, position.quantity * position.avg_cost]),
    );
    setWeightsInput(formatWeights(weights));
  }

  async function handleCompute() {
    await compute({
      instrument_returns: parseReturnsBySymbol(returnsInput),
      weights: parseWeights(weightsInput),
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Factor Model</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900">
        <p className="mb-1 font-medium">What this page does</p>
        <p className="mb-2">
          A factor model explains your portfolio's returns in terms of exposure to a handful of broad,
          well-known market forces — <strong>Market, Size, Value, Momentum, and Quality</strong> — instead
          of just which stocks you happen to own. It answers questions like "is my risk mostly just the
          overall market, or am I really making a bet on small-cap / momentum stocks?"
        </p>
        <p>
          <strong>Why it isn't fully tied to your real portfolio yet:</strong> this app doesn't have a live
          subscription to a real factor-data provider (like MSCI Barra or a Fama-French dataset), so the
          factor return series below is a synthetic, deterministic stand-in — useful for testing the math,
          not a real read on your actual factor exposure. Your position <em>weights</em> are real, though —
          click "Load Weights from Positions" below to pull them from your selected account. For a version
          that computes real betas against real ingested price history instead, see{" "}
          <Link to="/predict/factors" className="underline">
            Factor Forecast
          </Link>{" "}
          under Predictive Intelligence in the sidebar.
        </p>
      </div>

      <Card title="Inputs">
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Instrument Returns (SYMBOL: r1, r2, ...)
        </label>
        <textarea
          className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={4}
          value={returnsInput}
          onChange={(e) => setReturnsInput(e.target.value)}
        />
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Weights (SYMBOL: weight)
        </label>
        <textarea
          className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={3}
          value={weightsInput}
          onChange={(e) => setWeightsInput(e.target.value)}
        />
        <div className="mt-3 flex items-center gap-3">
          <Button onClick={handleCompute} disabled={loading}>
            {loading ? "Computing…" : "Compute Factor Exposure"}
          </Button>
          <Button variant="secondary" onClick={loadWeightsFromPositions} disabled={positions.length === 0}>
            Load Weights from Positions
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <Card title="Portfolio Factor Exposure">
        <FactorExposureChart exposures={data?.portfolio_exposures ?? {}} />
      </Card>

      <Card title="Factor Correlation">
        <CorrelationMatrix result={data?.factor_correlation ?? null} />
      </Card>

      <Card title="Instrument Betas">
        <FactorTable instrumentBetas={data?.instrument_betas ?? []} />
      </Card>
    </div>
  );
}
