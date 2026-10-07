import { useState } from "react";
import type { ForecastHorizon } from "../../api/types";
import { usePortfolioData } from "../../hooks/usePortfolioData";
import { HorizonSwitch, ModelEvidence, ResearchBanner, ScoreCells, modelFor, pct, scoreFor } from "../predictive/ForecastEvidence";
import { Card } from "../ui/Card";
import { ErrorBanner } from "../ui/ErrorBanner";
import { Spinner } from "../ui/Spinner";

/** Research scores for the selected account's holdings — the same stored
 * numbers every plan sees. Read-only: nothing here suggests a trade or a
 * weight, and none of it touches P&L, lots or tax. */
export function ResearchScoresCard({ accountId }: { accountId: number | null }) {
  const [horizon, setHorizon] = useState<ForecastHorizon>(21);
  const { portfolioData, loading, error } = usePortfolioData(accountId);
  const scores = portfolioData?.forecasts_by_symbol ?? {};
  const symbols = Object.keys(scores).sort();
  const info = modelFor(portfolioData?.forecast, horizon);
  const weakShare = portfolioData?.weak_share_by_horizon?.[`${horizon}d`] ?? null;

  return (
    <Card title="Research scores (holdings)">
      <div className="space-y-3">
        <ResearchBanner />
        {accountId === null ? (
          <p className="text-sm text-slate-400">Select an account above to see research scores for its holdings.</p>
        ) : loading ? (
          <Spinner />
        ) : error ? (
          <ErrorBanner message={error.message} />
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <HorizonSwitch value={horizon} onChange={setHorizon} />
              <p className="text-xs text-slate-500">
                As-of {portfolioData?.forecast?.as_of ?? "—"} · model {portfolioData?.forecast?.model_version ?? "not trained yet"} ·
                excess return vs SPY
              </p>
            </div>
            <ModelEvidence info={info} />
            {symbols.length === 0 ? (
              <p className="text-sm text-slate-400">No open holdings in this account.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead>
                    <tr className="text-left text-slate-500">
                      <th className="px-3 py-2 font-medium">Symbol</th>
                      <th className="px-3 py-2 font-medium">{horizon}-day expected excess · interval · up / flat / down</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {symbols.map((symbol) => (
                      <tr key={symbol}>
                        <td className="px-3 py-2 font-medium text-slate-900">{symbol}</td>
                        <td className="px-3 py-2">
                          <ScoreCells score={scoreFor(scores[symbol], horizon)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="text-xs text-slate-500">
              Share of portfolio weight in names whose {horizon}-day score leans negative: {pct(weakShare)}. Context
              only — not a suggestion to change positions.
            </p>
          </>
        )}
      </div>
    </Card>
  );
}
