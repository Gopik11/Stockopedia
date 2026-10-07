import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { MLSignalGauge } from "../components/predictive/MLSignalGauge";
import {
  BaselineTable,
  HorizonSwitch,
  ModelEvidence,
  ResearchBanner,
  ScoreCells,
  modelFor,
  scoreFor,
} from "../components/predictive/ForecastEvidence";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useMLSignals } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";
import type { MLSignalInput } from "../api/predictive";
import type { ForecastHorizon } from "../api/types";

function parsePrices(input: string): number[] {
  return input
    .split(",")
    .map((v) => Number(v.trim()))
    .filter((v) => !Number.isNaN(v));
}

const SAMPLE_PRICES = Array.from({ length: 60 }, (_, i) => (100 * Math.exp(0.0004 * i + 0.012 * Math.sin(i / 3.5))).toFixed(2)).join(", ");

export function MLSignalsPage() {
  const { entitlements } = useAuth();
  const hasLabs = Boolean(entitlements?.features?.labs);
  const [horizon, setHorizon] = useState<ForecastHorizon>(21);
  const [symbolInput, setSymbolInput] = useState("");
  const research = useMLSignals();
  const legacy = useMLSignals();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { portfolioData } = usePortfolioData(accountId);
  const holdingSymbols = Object.keys(portfolioData?.forecasts_by_symbol ?? {});

  const [pricesInput, setPricesInput] = useState(SAMPLE_PRICES);
  const [modelType, setModelType] = useState<NonNullable<MLSignalInput["model_type"]>>("gradient_boosting");

  async function loadScore(symbol?: string, nextHorizon: ForecastHorizon = horizon) {
    const chosen = (symbol ?? symbolInput).trim().toUpperCase();
    if (symbol) setSymbolInput(chosen);
    await research.compute({ symbol: chosen || undefined, horizon: nextHorizon, universe: hasLabs || undefined });
  }

  async function changeHorizon(next: ForecastHorizon) {
    setHorizon(next);
    if (research.data && hasLabs) await loadScore(undefined, next);
  }

  const forecast = research.data?.forecast ?? null;
  const info = modelFor(forecast, horizon);
  const legacyData = legacy.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">ML Signals</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <ResearchBanner />

      <Card title="Walk-forward research score">
        <div className="flex flex-wrap items-center gap-3">
          <HorizonSwitch value={horizon} onChange={changeHorizon} />
          <input
            aria-label="Symbol"
            className="w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
            placeholder="Symbol"
            value={symbolInput}
            onChange={(e) => setSymbolInput(e.target.value)}
          />
          <Button onClick={() => loadScore()} disabled={research.loading || (!symbolInput.trim() && !hasLabs)}>
            {research.loading ? "Loading…" : hasLabs ? "Show score and universe" : "Show score"}
          </Button>
        </div>
        {holdingSymbols.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {holdingSymbols.map((symbol) => (
              <button
                key={symbol}
                type="button"
                onClick={() => loadScore(symbol)}
                className="rounded-full border border-slate-300 px-3 py-1 text-xs font-medium text-slate-600"
              >
                {symbol}
              </button>
            ))}
          </div>
        )}
        <p className="mt-3 text-xs text-slate-400">
          Scores are read from the nightly run of the saved model — nothing is refit when you ask. Target: excess
          return versus SPY over 5, 21 or 63 trading days.
        </p>
        {research.error && <ErrorBanner message={research.error.message} />}

        {forecast && (
          <div className="mt-4 space-y-4">
            <p className="text-xs text-slate-500">
              As-of {forecast.as_of ?? "—"} · model {forecast.model_version ?? "not trained yet"} · features:{" "}
              {forecast.features.join(", ")}
            </p>
            {forecast.symbol && (
              <div className="rounded-lg border border-slate-200 p-4">
                <p className="text-sm text-slate-500">
                  {forecast.symbol} · {horizon}-day excess return vs {forecast.benchmark}
                </p>
                <div className="mt-1 text-sm">
                  <ScoreCells score={scoreFor(forecast.horizons, horizon)} />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Walk-forward sign hit rate for this horizon: {info?.sign_hit_rate != null ? `${(info.sign_hit_rate * 100).toFixed(1)}%` : "—"}
                </p>
                <Link to={`/stock/${forecast.symbol}`} className="mt-2 inline-block text-xs text-brand-600 underline">
                  Headlines for {forecast.symbol} (context only — not in the score)
                </Link>
              </div>
            )}
            <ModelEvidence info={info} />
            {info && <BaselineTable info={info} />}
            <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">
              {forecast.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      {research.data?.universe && (
        <Card title={`Universe — ${horizon}-day research scores, ranked by expected excess`}>
          {research.data.universe.length === 0 ? (
            <p className="text-sm text-slate-400">
              {info?.shipped === "flat"
                ? "No ranking for this horizon: the flat baseline ships because nothing beat a coin flip out of sample, so every name has an expected excess of 0."
                : "No ranked scores for this horizon (none scored yet, or every name has earnings inside the horizon)."}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead>
                  <tr className="text-left text-slate-500">
                    <th className="px-3 py-2 font-medium">#</th>
                    <th className="px-3 py-2 font-medium">Symbol</th>
                    <th className="px-3 py-2 font-medium">Expected excess · interval · up / flat / down</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {research.data.universe.map((row) => (
                    <tr key={row.symbol}>
                      <td className="px-3 py-2 text-slate-400">{row.rank}</td>
                      <td className="px-3 py-2 font-medium text-slate-900">{row.symbol}</td>
                      <td className="px-3 py-2">
                        <ScoreCells score={row} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-2 text-xs text-slate-400">
            Names with earnings inside the horizon are scored but not ranked.
          </p>
        </Card>
      )}

      <Card title="Legacy per-request model (unvalidated)">
        <p className="mb-3 text-xs text-amber-700">
          Experimental: this older model is refit on every request from the prices you paste, predicts next-day
          direction, and its accuracy is in-sample only — there is no walk-forward validation behind it.
        </p>
        <textarea
          aria-label="Prices"
          className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          rows={3}
          value={pricesInput}
          onChange={(e) => setPricesInput(e.target.value)}
        />
        <div className="flex items-center gap-3">
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            value={modelType}
            onChange={(e) => setModelType(e.target.value as NonNullable<MLSignalInput["model_type"]>)}
          >
            <option value="gradient_boosting">Gradient Boosting</option>
            <option value="random_forest">Random Forest</option>
          </select>
          <Button
            variant="secondary"
            onClick={() => legacy.compute({ prices: parsePrices(pricesInput), model_type: modelType })}
            disabled={legacy.loading}
          >
            {legacy.loading ? "Training…" : "Run legacy model"}
          </Button>
        </div>
        {legacy.error && <ErrorBanner message={legacy.error.message} />}
        {legacyData?.anomaly_detected && (
          <ErrorBanner message="The most recent period was flagged as a statistical anomaly (Isolation Forest)." />
        )}
        {legacyData && legacyData.probability_up !== null && (
          <div className="mt-4 space-y-4">
            <MLSignalGauge probabilityUp={legacyData.probability_up} probabilityDown={legacyData.probability_down ?? 0} />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatTile
                label="Short-Term Volatility Forecast"
                value={legacyData.short_term_volatility_forecast !== null ? `${(legacyData.short_term_volatility_forecast * 100).toFixed(1)}%` : "—"}
              />
              <StatTile
                label="In-sample accuracy (not a forecast metric)"
                value={legacyData.train_accuracy !== null ? `${(legacyData.train_accuracy * 100).toFixed(1)}%` : "—"}
              />
              <StatTile label="Anomalies in History" value={String(legacyData.num_anomalies_in_history ?? "—")} />
            </div>
            <GroupAttributionChart data={legacyData.feature_importances ?? {}} />
          </div>
        )}
      </Card>
    </div>
  );
}
