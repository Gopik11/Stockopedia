import { useEffect, useState } from "react";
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
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);

  const { positions } = usePositions(resolvedAccountId ?? undefined);

  // No hardcoded AAPL/MSFT samples — paste series, or load weights from the book.
  const [returnsInput, setReturnsInput] = useState("");
  const [weightsInput, setWeightsInput] = useState("");

  const { data, loading, error, compute } = useFactorExposure();

  function loadWeightsFromPositions() {
    const weights = Object.fromEntries(
      positions.map((position) => [position.instrument.symbol, position.quantity * position.avg_cost]),
    );
    setWeightsInput(formatWeights(weights));
  }

  useEffect(() => {
    if (positions.length > 0 && !weightsInput.trim()) {
      const weights = Object.fromEntries(
        positions.map((position) => [position.instrument.symbol, position.quantity * position.avg_cost]),
      );
      setWeightsInput(formatWeights(weights));
    }
  }, [positions, weightsInput]);

  async function handleCompute() {
    await compute({
      instrument_returns: parseReturnsBySymbol(returnsInput),
      weights: parseWeights(weightsInput),
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Factor Model</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
      </div>

      <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950" role="status">
        <p>
          <strong>Lab tool.</strong> Position weights can load from your selected account. Factor{" "}
          <em>return series</em> must still be pasted — this deployment has no live MSCI/Fama–French feed,
          so any synthetic series is for math testing only, not a real factor read on your book.
        </p>
        <p>
          Prefer betas against real ingested prices? Use{" "}
          <Link to="/predict/factors" className="underline">
            Factor Forecast
          </Link>{" "}
          under Predictive Intelligence.
        </p>
      </div>

      <Card title="Inputs">
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Instrument Returns (SYMBOL: r1, r2, ...)
        </label>
        <textarea
          className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={4}
          placeholder={"RELIANCE: 0.01, -0.02, ...\nTCS: 0.005, 0.01, ..."}
          value={returnsInput}
          onChange={(e) => setReturnsInput(e.target.value)}
        />
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Weights (SYMBOL: weight)
        </label>
        <textarea
          className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={3}
          placeholder="Loaded from positions when an account is selected"
          value={weightsInput}
          onChange={(e) => setWeightsInput(e.target.value)}
        />
        <div className="mt-3 flex items-center gap-3">
          <Button onClick={handleCompute} disabled={loading || !returnsInput.trim() || !weightsInput.trim()}>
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
