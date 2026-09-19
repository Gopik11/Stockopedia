import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { MLSignalGauge } from "../components/predictive/MLSignalGauge";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useMLSignals } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";
import type { MLSignalInput } from "../api/predictive";

function parsePrices(input: string): number[] {
  return input
    .split(",")
    .map((v) => Number(v.trim()))
    .filter((v) => !Number.isNaN(v));
}

const SAMPLE_PRICES = Array.from({ length: 60 }, (_, i) => (100 * Math.exp(0.0004 * i + 0.012 * Math.sin(i / 3.5))).toFixed(2)).join(", ");

export function MLSignalsPage() {
  const [pricesInput, setPricesInput] = useState(SAMPLE_PRICES);
  const [modelType, setModelType] = useState<NonNullable<MLSignalInput["model_type"]>>("gradient_boosting");
  const { data, loading, error, compute } = useMLSignals();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [mode, setMode] = useState<"holdings" | "paste">("paste");
  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const { portfolioData, loading: portfolioLoading } = usePortfolioData(accountId);

  const holdingSymbols = portfolioData?.symbols ?? [];
  const activeSymbol = selectedSymbol ?? holdingSymbols[0] ?? null;
  const canRunFromHoldings = mode === "holdings" && activeSymbol !== null;

  function handleAccountChange(id: number | null) {
    setAccountId(id);
    setMode(id === null ? "paste" : "holdings");
    setSelectedSymbol(null);
  }

  async function handleCompute() {
    const prices =
      mode === "holdings" && activeSymbol && portfolioData
        ? portfolioData.prices_by_symbol[activeSymbol]
        : parsePrices(pricesInput);
    await compute({ prices, model_type: modelType });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">ML Signals</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={handleAccountChange} />
      </div>

      <Card title="Inputs">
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
          <div className="mb-3">
            {accountId === null ? (
              <p className="text-sm text-slate-400">Select an account above to train on its real held-position price history.</p>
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
            className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
            rows={3}
            value={pricesInput}
            onChange={(e) => setPricesInput(e.target.value)}
          />
        )}
        <div className="flex items-center gap-3">
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            value={modelType}
            onChange={(e) => setModelType(e.target.value as NonNullable<MLSignalInput["model_type"]>)}
          >
            <option value="gradient_boosting">Gradient Boosting</option>
            <option value="random_forest">Random Forest</option>
          </select>
          <Button onClick={handleCompute} disabled={loading || (mode === "holdings" && !canRunFromHoldings)}>
            {loading ? "Training…" : "Run Signal Model"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      {data?.anomaly_detected && (
        <ErrorBanner message="The most recent period was flagged as a statistical anomaly (Isolation Forest)." />
      )}

      <Card title="Direction Probability">
        {data ? (
          <MLSignalGauge probabilityUp={data.probability_up} probabilityDown={data.probability_down} />
        ) : (
          <p className="text-sm text-slate-400">Run the model to see up/down probability.</p>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile
          label="Short-Term Volatility Forecast"
          value={data ? `${(data.short_term_volatility_forecast * 100).toFixed(1)}%` : "—"}
        />
        <StatTile label="Train Accuracy" value={data ? `${(data.train_accuracy * 100).toFixed(1)}%` : "—"} />
        <StatTile label="Anomalies in History" value={data ? String(data.num_anomalies_in_history) : "—"} />
      </div>

      <Card title="Feature Importances">
        <GroupAttributionChart data={data?.feature_importances ?? {}} />
      </Card>
    </div>
  );
}
