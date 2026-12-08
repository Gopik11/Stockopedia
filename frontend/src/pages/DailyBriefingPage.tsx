import { useEffect, useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { DailyBriefingPanel } from "../components/ai/DailyBriefingPanel";
import { useAccounts } from "../hooks/usePortfolio";
import { useDailyBriefing } from "../hooks/useAi";
import { usePortfolioData } from "../hooks/usePortfolioData";
import type { DailyBriefingInput } from "../api/ai";

function stdDev(values: number[]): number | null {
  if (values.length < 2) return null;
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const variance = values.reduce((a, b) => a + (b - mean) ** 2, 0) / (values.length - 1);
  return Math.sqrt(variance);
}

function buildBriefingInput(
  accountId: number,
  weights: Record<string, number>,
  returnsBySymbol: Record<string, number[]>,
): DailyBriefingInput {
  // Portfolio-level daily return series as weight-average of available symbols.
  const symbols = Object.keys(weights).filter((s) => (weights[s] ?? 0) > 0);
  const lengths = symbols.map((s) => (returnsBySymbol[s] ?? []).length).filter((n) => n > 0);
  const n = lengths.length ? Math.min(...lengths) : 0;
  const portReturns: number[] = [];
  for (let i = 0; i < n; i++) {
    let r = 0;
    let wSum = 0;
    for (const s of symbols) {
      const series = returnsBySymbol[s] ?? [];
      const w = weights[s] ?? 0;
      if (series.length >= n && w > 0) {
        r += w * series[series.length - n + i];
        wSum += w;
      }
    }
    portReturns.push(wSum > 0 ? r / wSum : 0);
  }
  const recent = portReturns.slice(-20);
  const prior = portReturns.slice(-60, -20);
  const vol = stdDev(recent);
  const prevVol = stdDev(prior);

  // Simple cumulative drawdown proxy on recent window.
  let peak = 1;
  let equity = 1;
  let maxDd = 0;
  for (const r of recent) {
    equity *= 1 + r;
    peak = Math.max(peak, equity);
    maxDd = Math.min(maxDd, equity / peak - 1);
  }

  const attribution =
    recent.length > 0 ? recent.reduce((a, b) => a + b, 0) : undefined;

  // Top contributor ≈ largest weight × its recent cumulative return.
  const top: Record<string, number> = {};
  const ranked = [...symbols].sort((a, b) => (weights[b] ?? 0) - (weights[a] ?? 0));
  for (const s of ranked.slice(0, 3)) {
    const series = returnsBySymbol[s] ?? [];
    const window = series.slice(-20);
    const cum = window.reduce((a, b) => a + b, 0);
    top[s] = (weights[s] ?? 0) * cum;
  }

  return {
    account_id: accountId,
    volatility: vol ?? undefined,
    previous_volatility: prevVol ?? undefined,
    max_drawdown: recent.length ? maxDd : undefined,
    attribution_return: attribution,
    top_contributors: Object.keys(top).length ? top : undefined,
    alerts: [],
  };
}

export function DailyBriefingPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);

  const { portfolioData, loading: portfolioLoading, error: portfolioError } = usePortfolioData(resolvedId);
  const { data, loading, error, generate } = useDailyBriefing();

  const canRun =
    resolvedId != null &&
    portfolioData != null &&
    Object.keys(portfolioData.weights).length > 0 &&
    !portfolioLoading;

  async function handleGenerate() {
    if (!resolvedId || !portfolioData) return;
    await generate(
      buildBriefingInput(resolvedId, portfolioData.weights, portfolioData.returns_by_symbol),
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">AI Daily Briefing</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedId} onChange={setAccountId} />
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950" role="status">
        Briefing metrics are derived from <strong>this account’s ingested prices and weights</strong> (recent
        vol, simple drawdown, top weight contributions). Narrative text is descriptive —{" "}
        <strong>not investment advice</strong>. Factor / optimization panels remain separate lab tools.
      </div>

      <Card title="Today's Briefing">
        <p className="mb-3 text-sm text-slate-500">
          Generates a short readout from the selected portfolio’s return history. No hardcoded sample symbols.
        </p>
        <div className="mb-4 flex items-center gap-3">
          <Button onClick={handleGenerate} disabled={!canRun || loading}>
            {loading ? "Generating…" : portfolioLoading ? "Loading holdings…" : "Generate Briefing"}
          </Button>
        </div>
        {portfolioError && <ErrorBanner message={portfolioError.message} />}
        {error && <ErrorBanner message={error.message} />}
        <DailyBriefingPanel briefing={data} />
      </Card>
    </div>
  );
}
