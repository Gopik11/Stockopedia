import { useEffect, useMemo, useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { usePredictiveInsights } from "../hooks/useAi";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";
import { apiRequest } from "../api/client";
import type { PredictiveInsightsInput } from "../api/ai";

type Snapshot = {
  regime?: { state: string; risk_on: boolean; detail: string } | null;
};

function stdDev(values: number[]): number | null {
  if (values.length < 2) return null;
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / (values.length - 1);
  return Math.sqrt(variance);
}

/** Build insights input from real portfolio returns/weights + optional market regime. */
function buildFromHoldings(
  weights: Record<string, number>,
  returnsBySymbol: Record<string, number[]>,
  regimeState: string | null | undefined,
): PredictiveInsightsInput {
  const entries = Object.entries(weights).filter(([, w]) => w > 0);
  entries.sort((a, b) => b[1] - a[1]);
  const top = entries[0];

  let volSpike = false;
  let volMsg: string | null = null;
  if (top) {
    const rets = returnsBySymbol[top[0]] ?? [];
    const recent = rets.slice(-20);
    const prior = rets.slice(-60, -20);
    const sRecent = stdDev(recent);
    const sPrior = stdDev(prior);
    if (sRecent != null && sPrior != null && sPrior > 1e-9) {
      const ratio = sRecent / sPrior;
      if (ratio >= 1.4) {
        volSpike = true;
        volMsg = `${ratio.toFixed(1)}× the prior 40-session vol on ${top[0]}`;
      }
    }
  }

  // Directional probability is not a calibrated model here — omit rather than invent figures.
  const regime =
    regimeState && /risk-?off/i.test(regimeState)
      ? "risk-off"
      : regimeState && /risk-?on/i.test(regimeState)
        ? "risk-on"
        : regimeState
          ? regimeState.toLowerCase()
          : null;

  return {
    volatility_spike_warning: volSpike,
    volatility_spike_message: volMsg,
    regime_label: regime,
    beta_drift_warnings: [],
    correlation_spike_warnings: [],
    concentrated_symbol: top?.[0],
    concentrated_weight: top?.[1],
  };
}

export function AIPredictiveInsightsPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);

  const { portfolioData, loading: portfolioLoading, error: portfolioError } = usePortfolioData(resolvedId);
  const [regimeState, setRegimeState] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    apiRequest<Snapshot>("/market/snapshot", { skipAuthRefresh: true })
      .then((s) => {
        if (!cancelled) setRegimeState(s.regime?.state ?? null);
      })
      .catch(() => {
        if (!cancelled) setRegimeState(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const { data, loading, error, generate } = usePredictiveInsights();

  const canRun = Boolean(
    resolvedId && portfolioData && Object.keys(portfolioData.weights).length > 0 && !portfolioLoading,
  );

  const preview = useMemo(() => {
    if (!portfolioData) return null;
    return buildFromHoldings(portfolioData.weights, portfolioData.returns_by_symbol, regimeState);
  }, [portfolioData, regimeState]);

  async function handleGenerate() {
    if (!portfolioData) return;
    await generate(buildFromHoldings(portfolioData.weights, portfolioData.returns_by_symbol, regimeState));
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">AI Predictive Insights</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedId} onChange={setAccountId} />
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950" role="status">
        Rule-based narrative from <strong>your account weights</strong>, recent return volatility, and the
        market regime strip — not a calibrated ML probability model and <strong>not investment advice</strong>.
        Directional “hit rates” are omitted unless a real model is wired.
      </div>

      <Card title="Actionable Insights">
        <p className="mb-3 text-sm text-slate-500">
          Builds a short readout from concentration, optional vol spikes on the largest weight, and current
          regime ({regimeState ?? "unknown"}). For deeper stress and correlation, use the Risk lab tools on
          the same account.
        </p>

        {portfolioError && <ErrorBanner message={portfolioError.message} />}

        {preview && (
          <ul className="mb-3 list-disc space-y-1 pl-5 text-xs text-slate-500">
            {preview.concentrated_symbol && (
              <li>
                Largest weight: {preview.concentrated_symbol}{" "}
                {preview.concentrated_weight != null
                  ? `(${(preview.concentrated_weight * 100).toFixed(1)}%)`
                  : ""}
              </li>
            )}
            {preview.regime_label && <li>Regime label: {preview.regime_label}</li>}
            {preview.volatility_spike_warning && preview.volatility_spike_message && (
              <li>Vol spike: {preview.volatility_spike_message}</li>
            )}
          </ul>
        )}

        <Button onClick={handleGenerate} disabled={!canRun || loading}>
          {loading ? "Generating…" : portfolioLoading ? "Loading holdings…" : "Generate Insights"}
        </Button>
        {!resolvedId && (
          <p className="mt-2 text-xs text-slate-400">Select an account with holdings to generate.</p>
        )}
        {error && <ErrorBanner message={error.message} />}

        {data ? (
          <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-slate-700">
            {data.insights.map((insight, index) => (
              <li key={index}>{insight}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-sm text-slate-400">Generate insights from the selected account.</p>
        )}
      </Card>
    </div>
  );
}
