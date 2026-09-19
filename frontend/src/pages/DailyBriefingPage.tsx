import { useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { DailyBriefingPanel } from "../components/ai/DailyBriefingPanel";
import { useAccounts } from "../hooks/usePortfolio";
import { useDailyBriefing } from "../hooks/useAi";

export function DailyBriefingPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { data, loading, error, generate } = useDailyBriefing();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">AI Daily Briefing</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Today's Briefing">
        <p className="mb-3 text-sm text-slate-500">
          Synthesizes risk, factor, attribution, and optimization figures into a short daily readout. This
          demo generates a briefing from illustrative figures — wire in the Factor Model, Attribution, and
          Optimization pages&apos; real results as they become available in a shared store.
        </p>
        <div className="mb-4 flex items-center gap-3">
          <Button
            onClick={() =>
              accountId &&
              generate({
                account_id: accountId,
                volatility: 0.22,
                previous_volatility: 0.18,
                factor_exposures: { market: 0.9, size: 0.1 },
                previous_factor_exposures: { market: 0.6, size: 0.1 },
                max_drawdown: -0.12,
                attribution_return: 0.015,
                top_contributors: { AAPL: 0.02 },
                alerts: [],
              })
            }
            disabled={!accountId || loading}
          >
            {loading ? "Generating…" : "Generate Briefing"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
        <DailyBriefingPanel briefing={data} />
      </Card>
    </div>
  );
}
