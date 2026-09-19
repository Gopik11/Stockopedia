import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { ConstraintsForm, type ConstraintsFormValues } from "../components/optimization/ConstraintsForm";
import { OptimizationResult } from "../components/optimization/OptimizationResult";
import { useAccounts } from "../hooks/usePortfolio";
import { useOptimization } from "../hooks/useOptimization";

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

function parseSectorCaps(input: string): Record<string, number> {
  const caps: Record<string, number> = {};
  for (const pair of input.split(",")) {
    const [sector, value] = pair.split(":");
    if (!sector || value === undefined) continue;
    const parsed = Number(value.trim());
    if (!Number.isNaN(parsed)) caps[sector.trim()] = parsed;
  }
  return caps;
}

export function OptimizationPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [returnsInput, setReturnsInput] = useState("AAPL: 0.01, 0.02, -0.01\nMSFT: 0.02, 0.01, -0.02");
  const [constraints, setConstraints] = useState<ConstraintsFormValues>({
    objective: "min_variance",
    maxWeight: 0.4,
    riskFreeRate: 0.02,
    sectorCapsText: "",
  });

  const { data, loading, error, optimize } = useOptimization();

  async function handleOptimize() {
    await optimize({
      returns: parseReturnsBySymbol(returnsInput),
      objective: constraints.objective,
      risk_free_rate: constraints.riskFreeRate,
      constraints: {
        max_weight: constraints.maxWeight,
        sector_caps: constraints.sectorCapsText ? parseSectorCaps(constraints.sectorCapsText) : undefined,
      },
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Portfolio Optimization</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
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
        <ConstraintsForm values={constraints} onChange={setConstraints} />
        <div className="mt-3">
          <Button onClick={handleOptimize} disabled={loading}>
            {loading ? "Optimizing…" : "Run Optimizer"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <Card title="Optimization Result">
        <OptimizationResult result={data} />
      </Card>
    </div>
  );
}
