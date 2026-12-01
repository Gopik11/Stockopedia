import { Fragment, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { HiddenGemsFilters } from "../api/hiddenGems";
import { stockSignalsApi } from "../api/stockSignals";
import type { HiddenGem, HiddenGemScoreKey } from "../api/types";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useHiddenGems } from "../hooks/useHiddenGems";
import { formatNumber } from "../market/format";
import { HiddenGemsScannerCard } from "../components/ai/HiddenGemsScannerCard";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

const SCORE_KEYS: HiddenGemScoreKey[] = ["F", "G", "V", "M", "S", "N", "I", "R"];
const SCORE_NAMES: Record<HiddenGemScoreKey, string> = {
  F: "Fundamentals",
  G: "Growth",
  V: "Valuation",
  M: "Early momentum",
  S: "Sector tailwind",
  N: "Sentiment",
  I: "Institutional (less crowded = higher)",
  R: "Risk (higher = safer)",
};
const LABEL_STYLES: Record<string, string> = {
  "Strong hidden gem candidate": "bg-green-50 text-green-700 border-green-200",
  "Moderate hidden gem candidate": "bg-blue-50 text-blue-700 border-blue-200",
  "Watchlist / emerging": "bg-amber-50 text-amber-700 border-amber-200",
  "Not a hidden gem": "bg-slate-50 text-slate-600 border-slate-200",
};
// "Strong fundamentals" and "moderate risk or safer" as sub-score floors.
const STRONG_FUNDAMENTALS_MIN_F = 7;
const MODERATE_RISK_MIN_R = 5;

function SubScoreBars({ scores }: { scores: HiddenGem["scores"] }) {
  return (
    <div className="flex items-end gap-1" aria-label="Sub-scores">
      {SCORE_KEYS.map((key) => (
        <div key={key} className="flex w-4 flex-col items-center" title={`${SCORE_NAMES[key]}: ${scores[key].toFixed(1)}`}>
          <div className="flex h-8 w-2 items-end rounded-sm bg-slate-100">
            <div className="w-2 rounded-sm bg-brand-500" style={{ height: `${Math.max(4, scores[key] * 10)}%` }} />
          </div>
          <span className="mt-0.5 text-[10px] text-slate-400">{key}</span>
        </div>
      ))}
    </div>
  );
}

function readFilters(params: URLSearchParams): HiddenGemsFilters {
  const number = (key: string) => (params.get(key) ? Number(params.get(key)) : undefined);
  return {
    sector: params.get("sector") || undefined,
    industry: params.get("industry") || undefined,
    cap: params.get("cap") || undefined,
    min_score: number("min_score"),
    min_F: number("min_F"),
    min_R: number("min_R"),
    improving_sentiment: params.get("improving_sentiment") === "true" || undefined,
    sort: params.get("sort") || undefined,
  };
}

export function HiddenGemsPage() {
  const langGraph = useLangGraphAccess();
  const [params, setParams] = useSearchParams();
  const filters = useMemo(() => readFilters(params), [params]);
  const { data, facets, loading, error, runActive } = useHiddenGems(filters);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [signalTickers, setSignalTickers] = useState<Set<string>>(new Set());

  useEffect(() => {
    let cancelled = false;
    stockSignalsApi
      .getLatest(500)
      .then((res) => {
        if (cancelled) return;
        setSignalTickers(new Set(res.ranked.map((r) => r.ticker.toUpperCase())));
      })
      .catch(() => {
        if (!cancelled) setSignalTickers(new Set());
      });
    return () => {
      cancelled = true;
    };
  }, [data?.scan_date]);

  function setFilter(key: string, value: string | undefined) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  const selectClass = "rounded-lg border border-slate-300 px-3 py-2 text-sm";
  const hasFilters = Array.from(params.keys()).length > 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Hidden Gems</h1>
        {data?.scan_date && (
          <p className="mt-1 text-sm text-slate-500">
            {data.universe} · {formatNumber(data.universe_size)} scanned, {data.finalists} finalists · scan{" "}
            {data.scan_date} ({data.scan_frequency}) · {data.engine_version}
          </p>
        )}
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
        {data?.disclaimer ??
          "Analytical discovery signals only — not investment advice and not a recommendation to buy, sell, or hold."}{" "}
        {data?.sentiment_source ?? "Headline sentiment is LLM-scored."}{" "}
        Select any symbol for current price and fundamentals, history, and Outlook analysis.
      </div>

      {error && <ErrorBanner message={error.message} />}
      {runActive && (
        <p className="text-sm text-slate-400">
          A new scan is in progress; showing the last complete scan. This page checks every 30 seconds.
        </p>
      )}
      {loading && !data && <p className="text-sm text-slate-400">Loading…</p>}

      {langGraph.research && <HiddenGemsScannerCard />}

      {data && !data.scan_date && (
        <Card>
          <p className="text-sm text-slate-500">
            No scan yet. The discovery scan runs weekly on Saturday across ~3,500 US-listed stocks.
          </p>
        </Card>
      )}

      {data?.scan_date && (
        <Card>
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Sector"
              className={selectClass}
              value={filters.sector ?? ""}
              onChange={(e) => setFilter("sector", e.target.value || undefined)}
            >
              <option value="">All sectors</option>
              {facets?.sectors.map((facet) => (
                <option key={facet.name} value={facet.name}>
                  {facet.name} ({facet.count})
                </option>
              ))}
            </select>
            <select
              aria-label="Industry"
              className={selectClass}
              value={filters.industry ?? ""}
              onChange={(e) => setFilter("industry", e.target.value || undefined)}
            >
              <option value="">All industries</option>
              {facets?.industries.map((facet) => (
                <option key={facet.name} value={facet.name}>
                  {facet.name} ({facet.count})
                </option>
              ))}
            </select>
            <select
              aria-label="Market cap"
              className={selectClass}
              value={filters.cap ?? ""}
              onChange={(e) => setFilter("cap", e.target.value || undefined)}
            >
              <option value="">All caps</option>
              <option value="small">Small ($300M–2B)</option>
              <option value="mid">Mid ($2–10B)</option>
              <option value="large">Large (&gt;$10B)</option>
            </select>
            <select
              aria-label="Minimum score"
              className={selectClass}
              value={filters.min_score !== undefined ? String(filters.min_score) : ""}
              onChange={(e) => setFilter("min_score", e.target.value || undefined)}
            >
              <option value="">Any score</option>
              <option value="80">Strong (80+)</option>
              <option value="60">Moderate or better (60+)</option>
              <option value="40">Watchlist or better (40+)</option>
            </select>
            <select
              aria-label="Sort by"
              className={selectClass}
              value={filters.sort ?? "score"}
              onChange={(e) => setFilter("sort", e.target.value === "score" ? undefined : e.target.value)}
            >
              <option value="score">Sort: Hidden Gem Score</option>
              {SCORE_KEYS.map((key) => (
                <option key={key} value={key}>
                  Sort: {SCORE_NAMES[key]}
                </option>
              ))}
            </select>
          </div>
          <div className="mt-3 flex flex-wrap gap-4 text-sm text-slate-600">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.min_F === STRONG_FUNDAMENTALS_MIN_F}
                onChange={(e) => setFilter("min_F", e.target.checked ? String(STRONG_FUNDAMENTALS_MIN_F) : undefined)}
              />
              Strong fundamentals (F ≥ {STRONG_FUNDAMENTALS_MIN_F})
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.min_R === MODERATE_RISK_MIN_R}
                onChange={(e) => setFilter("min_R", e.target.checked ? String(MODERATE_RISK_MIN_R) : undefined)}
              />
              Moderate risk or safer (R ≥ {MODERATE_RISK_MIN_R})
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={Boolean(filters.improving_sentiment)}
                onChange={(e) => setFilter("improving_sentiment", e.target.checked ? "true" : undefined)}
              />
              Improving sentiment (vs last scan)
            </label>
            {hasFilters && (
              <button
                type="button"
                className="text-xs font-medium text-brand-600 hover:underline"
                onClick={() => setParams(new URLSearchParams(), { replace: true })}
              >
                Clear filters
              </button>
            )}
          </div>
        </Card>
      )}

      {data?.scan_date && (
        <Card title={`Candidates — ${data.hidden_gems.length} of ${data.matched} matching`}>
          {data.hidden_gems.length === 0 ? (
            <p className="text-sm text-slate-500">No candidates match these filters.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead>
                  <tr className="text-left text-slate-500">
                    <th className="px-3 py-2 font-medium">Symbol</th>
                    <th className="px-3 py-2 font-medium">Sector / industry</th>
                    <th className="px-3 py-2 font-medium">Cap</th>
                    <th className="px-3 py-2 font-medium">Score</th>
                    <th className="px-3 py-2 font-medium">Sub-scores</th>
                    <th className="px-3 py-2 font-medium" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.hidden_gems.map((gem) => {
                    const dual = signalTickers.has(gem.ticker.toUpperCase());
                    return (
                      <Fragment key={gem.ticker}>
                        <tr>
                          <td className="px-3 py-2">
                            <Link
                              to={`/stock/${encodeURIComponent(gem.ticker)}`}
                              className="font-medium text-brand-700 hover:underline"
                            >
                              {gem.ticker}
                            </Link>
                            {dual && (
                              <span className="ml-2 rounded-full border border-violet-200 bg-violet-50 px-2 py-0.5 text-[10px] font-medium text-violet-700">
                                Both Labs
                              </span>
                            )}
                            <span className="block text-xs text-slate-400">
                              {gem.company_name} · {gem.exchange}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-slate-600">
                            {gem.sector}
                            <span className="block text-xs text-slate-400">{gem.industry}</span>
                          </td>
                          <td className="px-3 py-2 capitalize text-slate-600">{gem.market_cap_category}</td>
                          <td className="px-3 py-2">
                            <span className="font-semibold text-slate-900">{gem.hidden_gem_score.toFixed(1)}</span>
                            <span
                              className={`mt-1 block w-fit rounded-full border px-2 py-0.5 text-xs ${LABEL_STYLES[gem.label] ?? LABEL_STYLES["Not a hidden gem"]}`}
                            >
                              {gem.label}
                            </span>
                          </td>
                          <td className="px-3 py-2">
                            <SubScoreBars scores={gem.scores} />
                          </td>
                          <td className="px-3 py-2 text-right">
                            <button
                              type="button"
                              className="text-xs font-medium text-brand-600 hover:underline"
                              onClick={() => setExpanded(expanded === gem.ticker ? null : gem.ticker)}
                            >
                              {expanded === gem.ticker ? "Hide" : "Why"}
                            </button>
                          </td>
                        </tr>
                        {expanded === gem.ticker && (
                          <tr>
                            <td colSpan={6} className="bg-slate-50 px-3 py-3 text-xs text-slate-600">
                              <div className="grid gap-4 md:grid-cols-2">
                                <div>
                                  <p className="font-medium text-slate-500">Key drivers</p>
                                  <ul className="list-disc space-y-1 pl-4">
                                    {gem.key_drivers.map((driver) => (
                                      <li key={driver}>{driver}</li>
                                    ))}
                                  </ul>
                                </div>
                                <div>
                                  <p className="font-medium text-slate-500">Risk notes</p>
                                  {gem.risk_notes.length === 0 ? (
                                    <p className="text-slate-400">None flagged by the data.</p>
                                  ) : (
                                    <ul className="list-disc space-y-1 pl-4">
                                      {gem.risk_notes.map((note) => (
                                        <li key={note}>{note}</li>
                                      ))}
                                    </ul>
                                  )}
                                </div>
                              </div>
                              <p className="mt-2 text-slate-500">
                                {SCORE_KEYS.map((key) => `${key} ${gem.scores[key].toFixed(1)}`).join(" · ")}
                                {gem.sentiment_delta !== null &&
                                  ` · sentiment ${gem.sentiment_delta >= 0 ? "+" : ""}${gem.sentiment_delta.toFixed(2)} vs last scan`}
                              </p>
                              {gem.assumptions.length > 0 && (
                                <>
                                  <p className="mt-2 font-medium text-slate-500">Assumptions</p>
                                  <ul className="list-disc space-y-1 pl-4 text-slate-500">
                                    {gem.assumptions.map((note) => (
                                      <li key={note}>{note}</li>
                                    ))}
                                  </ul>
                                </>
                              )}
                              <p className="mt-3">
                                <Link
                                  to={`/stock/${encodeURIComponent(gem.ticker)}`}
                                  className="font-medium text-brand-600 hover:underline"
                                >
                                  Open full detail (current · history · outlook) →
                                </Link>
                              </p>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs text-slate-400">
            {data.methodology} "Both Labs" means the symbol also appears on the latest Stock Signals ranking.
          </p>
        </Card>
      )}
    </div>
  );
}
