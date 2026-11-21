import { useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { HiddenGemsScannerCard } from "../components/ai/HiddenGemsScannerCard";
import { WeeklyReportCard } from "../components/ai/WeeklyReportCard";
import { useAccounts } from "../hooks/usePortfolio";
import { Card } from "../components/ui/Card";

export function LangGraphAnalysisPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [symbol, setSymbol] = useState("AAPL");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">LangGraph Analysis</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card>
        <p className="mb-2 text-sm text-slate-600">
          Multi-step, explainable analysis workflows. All outputs are descriptive conditions only — never direct recommendations.
        </p>
        <label className="text-sm text-slate-600">
          Symbol for holdings analysis:{" "}
          <input
            type="text"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            className="ml-2 w-24 rounded border px-2 py-1 text-sm"
            placeholder="AAPL"
          />
        </label>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <HoldingsAnalysisCard symbol={symbol} accountId={accountId} />
        <HiddenGemsScannerCard />
      </div>

      <WeeklyReportCard accountId={accountId} />
    </div>
  );
}
