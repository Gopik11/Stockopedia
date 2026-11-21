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
        <h1 className="text-2xl font-semibold text-slate-900">Intelligent Analysis</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card>
        <p className="mb-2 text-sm text-slate-600">
          Thorough, multi-step analysis of market conditions, technical performance, sentiment, and stored signals.
          Now includes statistical regime classification (heuristic + simplified Markov switching + Kalman trend)
          from the existing predictive module.
        </p>
        <p className="mb-3 text-xs text-slate-400">
          An exploratory Gaussian Mixture Model prototype is available in the backend for future richer clustering.
          All outputs remain descriptive conditions only.
        </p>
        <label className="text-sm text-slate-600">
          Symbol:{" "}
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
