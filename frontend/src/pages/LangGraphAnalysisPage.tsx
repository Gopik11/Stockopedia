import { useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { HiddenGemsScannerCard } from "../components/ai/HiddenGemsScannerCard";
import { WeeklyReportCard } from "../components/ai/WeeklyReportCard";
import { useAccounts } from "../hooks/usePortfolio";
import { Card } from "../components/ui/Card";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

export function LangGraphAnalysisPage() {
  const { enabled, research } = useLangGraphAccess();
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [symbol, setSymbol] = useState("");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">LangGraph Analysis</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card>
        <p className="mb-2 text-sm text-slate-600">
          Multi-step, explainable analysis built from your stored prices and signals: momentum, volatility, trend,
          the stock's own price regime, headline sentiment and the market regime. Descriptive conditions only —
          never predictions or recommendations.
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

      {!enabled ? (
        <Card>
          <p className="text-sm text-slate-500">LangGraph analysis isn't enabled on this deployment.</p>
        </Card>
      ) : (
        <>
          {research ? (
            <div className="grid gap-6 lg:grid-cols-2">
              <HoldingsAnalysisCard symbol={symbol} accountId={accountId} />
              <HiddenGemsScannerCard />
            </div>
          ) : (
            <Card>
              <p className="text-sm text-slate-500">
                Holdings analysis and the scanner use research data, which needs the Lab plan and isn't offered on
                every market.
              </p>
            </Card>
          )}
          <WeeklyReportCard accountId={accountId} />
        </>
      )}
    </div>
  );
}
