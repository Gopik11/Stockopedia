import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { VolatilitySummary } from "../components/predictive/VolatilitySummary";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useVolatilityForecast } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";

function parsePrices(input: string): number[] {
  return input
    .split(",")
    .map((v) => Number(v.trim()))
    .filter((v) => !Number.isNaN(v));
}

const SAMPLE_PRICES = Array.from({ length: 60 }, (_, i) => (100 * Math.exp(0.0003 * i + 0.01 * Math.sin(i / 3))).toFixed(2)).join(", ");

function formatVolPct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

export function VolatilityForecastPage() {
  const [pricesInput, setPricesInput] = useState(SAMPLE_PRICES);
  const { data, loading, error, compute } = useVolatilityForecast();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [mode, setMode] = useState<"holdings" | "paste">("paste");
  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const { portfolioData, loading: portfolioLoading } = usePortfolioData(accountId);

  const holdingSymbols = portfolioData?.symbols ?? [];
  const activeSymbol = selectedSymbol ?? holdingSymbols[0] ?? null;
  const canRunFromHoldings = mode === "holdings" && activeSymbol !== null;

  // Real ingested dates for the active symbol, when in "My Holdings" mode —
  // undefined in "Paste Data" mode, since pasted numbers have no real date.
  const activeDates =
    mode === "holdings" && activeSymbol && portfolioData ? portfolioData.dates_by_symbol[activeSymbol] : undefined;

  // A trailing/rolling series (EWMA, rolling realized vol, ...) always ends on
  // the same most-recent date the price history does — slicing the last N
  // dates off the full date array lines up with it exactly, regardless of the
  // specific window size used to compute that series.
  function labelsFor(series: number[]): string[] | undefined {
    return activeDates?.slice(-series.length);
  }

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

  const rollingHistory = data ? data.rolling_series.slice(-20) : [];
  const rollingHistoryLabels = labelsFor(rollingHistory);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Volatility Forecast</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={handleAccountChange} />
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
            {accountId === null ? (
              <p className="text-sm text-slate-400">Select an account above to forecast from its real held-position price history.</p>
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
            {loading ? "Fitting models…" : "Run Forecast"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      {data?.spike_warning && <ErrorBanner message={data.spike_message ?? "Volatility spike detected"} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile label="EWMA Current" value={data ? `${(data.ewma_current * 100).toFixed(1)}%` : "—"} />
        <StatTile
          label="GARCH Persistence (α+β)"
          value={data ? data.garch.persistence.toFixed(3) : "—"}
        />
        <StatTile label="EGARCH γ (asymmetry)" value={data ? data.egarch.gamma.toFixed(3) : "—"} />
      </div>

      <Card title="EWMA Real-Time Volatility">
        <ForecastLineChart
          series={data?.ewma_series ?? []}
          labels={labelsFor(data?.ewma_series ?? [])}
          valueFormatter={formatVolPct}
        />
        {data && <VolatilitySummary annualizedVolatility={data.ewma_current} />}
      </Card>

      <Card title="Rolling Realized Volatility">
        <ForecastLineChart
          series={data?.rolling_series ?? []}
          labels={labelsFor(data?.rolling_series ?? [])}
          color="#0891b2"
          valueFormatter={formatVolPct}
        />
        {data && data.rolling_series.length > 0 && (
          <VolatilitySummary annualizedVolatility={data.rolling_series[data.rolling_series.length - 1]} />
        )}
      </Card>

      <Card title="GARCH(1,1) Forecast">
        <ForecastLineChart
          series={rollingHistory}
          forecastSeries={data?.garch_forecast ?? []}
          labels={rollingHistoryLabels}
          valueFormatter={formatVolPct}
        />
        {data && data.garch_forecast.length > 0 && (
          <VolatilitySummary annualizedVolatility={data.garch_forecast[0]} />
        )}
      </Card>

      <Card title="EGARCH Forecast (Asymmetric)">
        <ForecastLineChart
          series={rollingHistory}
          forecastSeries={data?.egarch_forecast ?? []}
          labels={rollingHistoryLabels}
          color="#9333ea"
          valueFormatter={formatVolPct}
        />
        {data && data.egarch_forecast.length > 0 && (
          <VolatilitySummary annualizedVolatility={data.egarch_forecast[0]} />
        )}
      </Card>
    </div>
  );
}
