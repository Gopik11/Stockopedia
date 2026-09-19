import { useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { SummaryPanel } from "../components/ai/SummaryPanel";
import { useAccounts } from "../hooks/usePortfolio";
import { useAiSummary } from "../hooks/useAi";

export function AiConsolePage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { data, loading, error, generate } = useAiSummary();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">AI Console</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Portfolio Summary">
        <div className="mb-4 flex items-center gap-3">
          <Button onClick={() => accountId && generate(accountId)} disabled={!accountId || loading}>
            {loading ? "Generating…" : "Generate Summary"}
          </Button>
          {loading && <Spinner />}
        </div>
        {error && <ErrorBanner message={error.message} />}
        <SummaryPanel summary={data} />
      </Card>

      <Card title="Ask a Question">
        <p className="text-sm text-slate-400">
          Conversational queries aren&apos;t wired up yet — the backend AI service currently exposes only
          the rule-based summary above. This panel is a placeholder for when a chat-style endpoint ships.
        </p>
        <textarea
          className="mt-3 w-full rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-400"
          rows={3}
          placeholder="Coming soon…"
          disabled
        />
      </Card>
    </div>
  );
}
