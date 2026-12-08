import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { RegimeBadge } from "../components/predictive/RegimeBadge";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useRegimeDetection } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";

function parsePrices(input: string): number[] {
  return input
    .split(",")
    .map((v) => Number(v.trim()))
    .filter((v) => !Number.isNaN(v));
}

const SAMPLE_PRICES = Array.from({ length: 80 }, (_, i) => (100 * Math.exp(0.0004 * i + 0.015 * Math.sin(i / 4))).toFixed(2)).join(", ");

export function RegimeDetectionPage() {
  const [pricesInput, setPricesInput] = useState(SAMPLE_PRICES);
  const { data, loading, error, compute } = useRegimeDetection();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);
  const [mode, setMode] = useState<"holdings" | "paste">("holdings");
  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const { portfolioData, loading: portfolioLoading } = usePortfolioData(resolvedAccountId);

  const holdingSymbols = portfolioData?.symbols ?? [];
  const activeSymbol = selectedSymbol ?? holdingSymbols[0] ?? null;
  const canRunFromHoldings = mode === "holdings" && activeSymbol !== null;

  function handleAccountChange(id: number | null) {
    setAccountId(id);
    setMode(id === null ? "paste" : "holdings");
    setSelectedSymbol(null);
  }

  async function handleCompute() {
    if (mode === "holdings" && activeSymbol && portfolioData) {
      await compute({ prices: portfolioData.prices_by_symbol[activeSymbol] });
    } else {
      await compute({ prices: parsePrices(pricesInput) });
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Regime Detection</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={handleAccountChange} />
      </div>

      <Card title="Data Source">
        <div className="mb-3 flex gap-2">
          <button
            type="button"
            onClick={() => setMode("holdings")}
            className={`rounded-lg border px-3 py-1.5 text-sm font-medium ${
              mode === "holdings" ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
            }`}
          >
            My Holdings
          </button>
          <button
            type="button"
            onClick={() => setMode("paste")}
            className={`rounded-lg border px-3 py-1.5 text-sm font-medium ${
              mode === "paste" ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
            }`}
          >
            Paste Data
          </button>
        </div>

        {mode === "holdings" ? (
          <div>
            {resolvedAccountId === null ? (
              <p className="text-sm text-slate-400">Select an account above to detect the regime from its real held-position price history.</p>
            ) : portfolioLoading ? (
              <p className="text-sm text-slate-400">Loading real price history…</p>
            ) : holdingSymbols.length === 0 ? (
              <p className="text-sm text-slate-400">
                No held symbol has at least {portfolioData?.min_history_length ?? 35} days of real ingested price
                history yet. Switch to "Paste Data", or ingest more history from the Data Validation page.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {holdingSymbols.map((symbol) => (
                  <button
                    key={symbol}
                    type="button"
                    onClick={() => setSelectedSymbol(symbol)}
                    className={`rounded-full border px-3 py-1 text-xs font-medium ${
                      symbol === activeSymbol
                        ? "border-brand-600 bg-brand-50 text-brand-700"
                        : "border-slate-300 text-slate-600"
                    }`}
                  >
                    {symbol}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <textarea
            className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
            rows={3}
            value={pricesInput}
            onChange={(e) => setPricesInput(e.target.value)}
          />
        )}

        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading || (mode === "holdings" && !canRunFromHoldings)}>
            {loading ? "Classifying…" : "Detect Regime"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <Card title="Current Regime">
        {data ? (
          <div className="space-y-3">
            <RegimeBadge label={data.current_regime.label} />
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <StatTile label="Volatility" value={`${(data.current_regime.volatility * 100).toFixed(1)}%`} />
              <StatTile label="Vol Ratio" value={data.current_regime.volatility_ratio.toFixed(2)} />
              <StatTile label="Drawdown" value={`${(data.current_regime.drawdown * 100).toFixed(1)}%`} />
              <StatTile
                label="Trend (Kalman)"
                value={`${data.kalman_trend.direction} (${data.kalman_trend.current_trend.toFixed(3)})`}
              />
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">Run detection to see the current regime.</p>
        )}
      </Card>

      <Card title="Regime History">
        {data && data.regime_history.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {data.regime_history.map((point) => (
              <RegimeBadge key={point.index} label={point.label} />
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No regime history yet.</p>
        )}
      </Card>

      <Card title="Kalman Filter Trend (Price Level)">
        <ForecastLineChart series={data?.kalman_trend.level ?? []} color="#0891b2" />
      </Card>

      <Card title="Two-State Markov Switching">
        {data ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <StatTile label="Current State" value={data.markov_switching.current_state} />
            <StatTile
              label="Low-Vol Persistence"
              value={`${(data.markov_switching.persistence["low-vol"] * 100).toFixed(0)}%`}
            />
            <StatTile
              label="High-Vol Persistence"
              value={`${(data.markov_switching.persistence["high-vol"] * 100).toFixed(0)}%`}
            />
          </div>
        ) : (
          <p className="text-sm text-slate-400">Run detection to see regime-switching state.</p>
        )}
      </Card>
    </div>
  );
}
