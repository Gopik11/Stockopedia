import { Fragment, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { hiddenGemsApi } from "../api/hiddenGems";
import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useStockSignals } from "../hooks/useStockSignals";
import type { SignalDirection } from "../api/types";

const DIRECTION_STYLES: Record<SignalDirection, string> = {
  "Likely Up": "bg-green-50 text-green-700 border-green-200",
  "Neutral / Uncertain": "bg-slate-50 text-slate-600 border-slate-200",
  "Likely Down": "bg-red-50 text-red-700 border-red-200",
};

function DirectionBadge({ label, direction }: { label: string; direction: SignalDirection }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs ${DIRECTION_STYLES[direction]}`}>
      <span className="text-slate-400">{label}</span>
      {direction}
    </span>
  );
}

function SymbolCell({ ticker, companyName, dual }: { ticker: string; companyName: string; dual: boolean }) {
  return (
    <td className="px-3 py-2">
      <Link to={`/stock/${encodeURIComponent(ticker)}`} className="font-medium text-brand-700 hover:underline">
        {ticker}
      </Link>
      {dual && (
        <span className="ml-2 rounded-full border border-violet-200 bg-violet-50 px-2 py-0.5 text-[10px] font-medium text-violet-700">
          Both Labs
        </span>
      )}
      <span className="block text-xs text-slate-400">{companyName}</span>
    </td>
  );
}

export function StockSignalsPage() {
  const { currentUser } = useAuth();
  const { data, loading, starting, runActive, runMessage, error, runNow } = useStockSignals();
  const [expanded, setExpanded] = useState<string | null>(null);
  const [gemTickers, setGemTickers] = useState<Set<string>>(new Set());
  // Starting a run is superadmin-only (enforced by the backend too): it's a
  // platform-wide 15-25 minute job, so tenants rely on the nightly run.
  const canRun = Boolean(currentUser?.is_platform_admin && currentUser.platform_role === "superadmin");

  useEffect(() => {
    let cancelled = false;
    hiddenGemsApi
      .getLatest()
      .then((res) => {
        if (cancelled) return;
        setGemTickers(new Set(res.hidden_gems.map((g) => g.ticker.toUpperCase())));
      })
      .catch(() => {
        if (!cancelled) setGemTickers(new Set());
      });
    return () => {
      cancelled = true;
    };
  }, [data?.run_date]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Stock Signals</h1>
          {data?.run_date && (
            <p className="mt-1 text-sm text-slate-500">
              {data.universe} ({data.universe_size} scored, list as of {data.universe_as_of}) · run {data.run_date} ·{" "}
              {data.engine_version}
            </p>
          )}
        </div>
        {canRun && (
          <Button variant="secondary" onClick={runNow} disabled={starting || runActive}>
            {runActive ? "Run in progress…" : starting ? "Starting…" : "Run now"}
          </Button>
        )}
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
        {data?.disclaimer ??
          "Analytical signals only — not investment advice and not a recommendation to buy, sell, or hold."}{" "}
        {data?.sentiment_source ?? "Headline sentiment is LLM-scored."}{" "}
        Select any symbol for current price and fundamentals, history, and Outlook analysis.
      </div>

      {error && <ErrorBanner message={error.message} />}
      {runMessage && <p className="text-sm text-slate-500">{runMessage}</p>}
      {runActive && (
        <p className="text-sm text-slate-400">This page checks for results every 30 seconds while the run is in progress.</p>
      )}
      {loading && !data && <p className="text-sm text-slate-400">Loading…</p>}

      {data && data.ranked.length === 0 && (
        <Card>
          <p className="text-sm text-slate-500">
            No scores yet. The nightly run scores the S&P 500 after the US close on weekdays
            {canRun ? ", or start one now (a full run takes roughly 15-25 minutes)." : "."}
          </p>
        </Card>
      )}

      {data && data.selected_stocks.length > 0 && (
        <Card title="Today's selection">
          <p className="mb-3 text-xs text-slate-400">{data.selection_rule}</p>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {data.selected_stocks.map((stock) => {
              const dual = gemTickers.has(stock.ticker.toUpperCase());
              return (
                <div key={stock.ticker} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex items-baseline justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/stock/${encodeURIComponent(stock.ticker)}`}
                        className="font-semibold text-brand-700 hover:underline"
                      >
                        {stock.ticker}
                      </Link>
                      {dual && (
                        <span className="rounded-full border border-violet-200 bg-violet-50 px-2 py-0.5 text-[10px] font-medium text-violet-700">
                          Both Labs
                        </span>
                      )}
                    </div>
                    <span className="text-sm text-slate-500">{stock.composite_score.toFixed(1)}</span>
                  </div>
                  <p className="text-sm text-slate-500">{stock.company_name}</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    <DirectionBadge label="Day" direction={stock.direction_next_day} />
                    <DirectionBadge label="Week" direction={stock.direction_next_week} />
                    <DirectionBadge label="Month" direction={stock.direction_next_month} />
                  </div>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-600">
                    {stock.key_reasons.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {data && data.ranked.length > 0 && (
        <Card title={`Ranking — top ${data.ranked.length}`}>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="px-3 py-2 font-medium">#</th>
                  <th className="px-3 py-2 font-medium">Symbol</th>
                  <th className="px-3 py-2 font-medium">Sector</th>
                  <th className="px-3 py-2 font-medium">Composite</th>
                  <th className="px-3 py-2 font-medium">Direction</th>
                  <th className="px-3 py-2 font-medium">F / T / S / N</th>
                  <th className="px-3 py-2 font-medium" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.ranked.map((row) => (
                  <Fragment key={row.ticker}>
                    <tr>
                      <td className="px-3 py-2 text-slate-400">{row.rank}</td>
                      <SymbolCell
                        ticker={row.ticker}
                        companyName={row.company_name}
                        dual={gemTickers.has(row.ticker.toUpperCase())}
                      />
                      <td className="px-3 py-2 text-slate-600">{row.sector}</td>
                      <td className="px-3 py-2 text-slate-900">{row.composite_week.toFixed(1)}</td>
                      <td className="px-3 py-2">
                        <div className="flex flex-wrap gap-1">
                          <DirectionBadge label="D" direction={row.direction_next_day} />
                          <DirectionBadge label="W" direction={row.direction_next_week} />
                          <DirectionBadge label="M" direction={row.direction_next_month} />
                        </div>
                      </td>
                      <td className="px-3 py-2 text-xs text-slate-500">
                        {row.financial_score.toFixed(1)} / {row.trend_score_week.toFixed(1)} /{" "}
                        {row.sector_score.toFixed(1)} / {row.sentiment_score.toFixed(1)}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          className="text-xs font-medium text-brand-600 hover:underline"
                          onClick={() => setExpanded(expanded === row.ticker ? null : row.ticker)}
                        >
                          {expanded === row.ticker ? "Hide" : "Why"}
                        </button>
                      </td>
                    </tr>
                    {expanded === row.ticker && (
                      <tr>
                        <td colSpan={7} className="bg-slate-50 px-3 py-3 text-xs text-slate-600">
                          <ul className="list-disc space-y-1 pl-4">
                            {row.key_reasons.map((reason) => (
                              <li key={reason}>{reason}</li>
                            ))}
                          </ul>
                          {row.assumptions.length > 0 && (
                            <>
                              <p className="mt-2 font-medium text-slate-500">Assumptions</p>
                              <ul className="list-disc space-y-1 pl-4 text-slate-500">
                                {row.assumptions.map((note) => (
                                  <li key={note}>{note}</li>
                                ))}
                              </ul>
                            </>
                          )}
                          <p className="mt-3">
                            <Link
                              to={`/stock/${encodeURIComponent(row.ticker)}`}
                              className="font-medium text-brand-600 hover:underline"
                            >
                              Open full detail (current · history · outlook) →
                            </Link>
                          </p>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-slate-400">
            F / T / S / N = financial strength, 20-day trend, sector momentum, headline sentiment (each 0-10), weighted
            30 / 25 / 20 / 25. Composite shown is the week horizon. "Both Labs" means the symbol is also a Hidden Gems
            finalist on the latest scan.
          </p>
        </Card>
      )}
    </div>
  );
}
