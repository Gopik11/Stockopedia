import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Modal } from "../components/ui/Modal";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { VolatilitySummary } from "../components/predictive/VolatilitySummary";
import { RegimeBadge } from "../components/predictive/RegimeBadge";
import { MLSignalGauge } from "../components/predictive/MLSignalGauge";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { TradeForm, toCreateTradeInput, type TradeFormValues } from "../components/portfolio/TradeForm";
import { useFundamentals, useNews, usePriceHistory } from "../hooks/useMarketData";
import { useCompanySynopsis } from "../hooks/useAi";
import { usePositionsSummary, useCreateTrade } from "../hooks/usePortfolio";
import { useVolatility, useDrawdown } from "../hooks/useAnalytics";
import { useVolatilityForecast, useRegimeDetection, useMLSignals } from "../hooks/usePredictive";
import { useBacktest } from "../hooks/useBacktest";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import type { TradeType } from "../api/types";
import { formatCompactMoney, formatMoney as formatCurrency, formatNumber } from "../market/format";
import { useMarket } from "../market/MarketProvider";
import { isEtf } from "../utils/assetType";
import { FinancialsPanel } from "../components/FinancialsPanel";

const PERIODS = [
  { label: "1M", days: 21 },
  { label: "3M", days: 63 },
  { label: "6M", days: 126 },
  { label: "1Y", days: 252 },
  { label: "All", days: Infinity },
] as const;

type Tab = "overview" | "historical" | "financials" | "outlook";

/** Amount in the deployment market currency (USD or INR) — never hardcode $. */
function formatPrice(value: number): string {
  return formatCurrency(value, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatCompact(value: number): string {
  return formatCompactMoney(value);
}

/** User-facing message for provider failures — never show raw API/vendor text. */
function friendlyProviderError(message: string, fallback: string): string {
  const m = (message || "").toLowerCase();
  if (
    m.includes("401")
    || m.includes("403")
    || m.includes("api key")
    || m.includes("anthropic")
    || m.includes("yahoo")
    || m.includes("currently down")
    || m.includes("rate limit")
    || m.includes("timeout")
    || m.includes("502")
    || m.includes("503")
  ) {
    return fallback;
  }
  if (message && message.length > 160) return fallback;
  return message || fallback;
}

function formatFundamental(value: number | null, formatter: (v: number) => string): string {
  return value === null || value === undefined ? "—" : formatter(value);
}

function formatPct(value: number, signed = false): string {
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function pnlClass(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return undefined as unknown as string;
}

export function StockDetailPage() {
  const { symbol: rawSymbol = "" } = useParams<{ symbol: string }>();
  const market = useMarket();
  // India instruments are exchange-qualified (NSE:TCS). Bare TCS from old links
  // is treated as the primary NSE listing so price history and fundamentals join.
  const symbol = (() => {
    const s = decodeURIComponent(rawSymbol).trim().toUpperCase();
    if (market.code === "IN" && s && !s.includes(":") && !s.startsWith("^")) {
      return `NSE:${s}`;
    }
    return s;
  })();
  const etf = isEtf(symbol);
  const [searchParams] = useSearchParams();
  const accountId = searchParams.get("accountId") ? Number(searchParams.get("accountId")) : null;
  const langGraph = useLangGraphAccess();
  const [tab, setTab] = useState<Tab>("overview");

  const { priceHistory, loading: priceLoading, error: priceError } = usePriceHistory(symbol);
  const prices = useMemo(() => priceHistory.points.map((p) => p.close_price), [priceHistory]);

  const research = Boolean(market.features.research);
  const { data: companySynopsis, loading: synopsisLoading, error: synopsisError } = useCompanySynopsis(
    research ? symbol : undefined,
  );
  const { fundamentals, loading: fundamentalsLoading, error: fundamentalsError } = useFundamentals(symbol);
  const { news, loading: newsLoading, error: newsError } = useNews(symbol);

  const { summary } = usePositionsSummary(accountId ?? undefined);
  const position = summary.positions.find((p) => p.symbol === symbol) ?? null;

  const [periodDays, setPeriodDays] = useState<number>(252);
  const chartPrices = useMemo(
    () => (Number.isFinite(periodDays) ? prices.slice(-periodDays) : prices),
    [prices, periodDays],
  );
  const chartDates = useMemo(() => {
    const dates = priceHistory.points.map((p) => p.price_date);
    return Number.isFinite(periodDays) ? dates.slice(-periodDays) : dates;
  }, [priceHistory, periodDays]);

  const periodReturn = chartPrices.length >= 2
    ? chartPrices[chartPrices.length - 1] / chartPrices[0] - 1
    : null;
  const latestHistoryDate = chartDates[chartDates.length - 1] ?? null;
  const high52 = prices.length ? Math.max(...prices.slice(-252)) : null;
  const low52 = prices.length ? Math.min(...prices.slice(-252)) : null;

  const { data: volData, loading: volLoading, error: volError, compute: computeVolatility } = useVolatility();
  const { data: drawdownData, loading: drawdownLoading, error: drawdownError, compute: computeDrawdown } = useDrawdown();
  const { data: forecastData, loading: forecastLoading, error: forecastError, compute: computeForecast } = useVolatilityForecast();
  const { data: regimeData, loading: regimeLoading, error: regimeError, compute: computeRegime } = useRegimeDetection();
  const { data: mlData, loading: mlLoading, error: mlError, compute: computeML } = useMLSignals();
  const { results: backtestResults } = useBacktest();
  const backtestResult = backtestResults.find((r) => r.symbol === symbol) ?? null;

  const analysisLoading = volLoading || drawdownLoading || forecastLoading || regimeLoading || mlLoading;
  const analysisError = volError || drawdownError || forecastError || regimeError || mlError;
  const [analysisRun, setAnalysisRun] = useState(false);

  const MIN_ANALYSIS_LENGTH = 35;
  const canRunAnalysis = prices.length >= MIN_ANALYSIS_LENGTH;

  async function runAnalysis() {
    setAnalysisRun(true);
    await Promise.allSettled([
      computeVolatility(prices),
      computeDrawdown(prices),
      computeForecast({ prices }),
      computeRegime({ prices }),
      ...(research ? [computeML({ prices })] : []),
    ]);
  }

  const { submit } = useCreateTrade();
  const [quickTrade, setQuickTrade] = useState<TradeType | null>(null);

  async function handleTradeSubmit(values: TradeFormValues) {
    const trade = await submit(toCreateTradeInput(values));
    setQuickTrade(null);
    return trade;
  }

  const latestPrice = position?.has_price_data ? position.last_price! : prices[prices.length - 1];
  const dayChangePct = position?.day_change_pct ?? null;

  const tabs: { id: Tab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "historical", label: "Historical" },
    { id: "financials", label: "Financials" },
    { id: "outlook", label: "Outlook" },
  ];

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between text-sm">
        <Link to="/dashboard" className="text-brand-600 hover:underline">
          ← Daily Intelligence
        </Link>
        <div className="flex gap-3">
          <Link to="/market" className="text-slate-500 hover:text-slate-700">
            Market
          </Link>
          <Link to="/holdings" className="text-slate-500 hover:text-slate-700">
            Holdings
          </Link>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-baseline gap-3">
              <h1 className="text-3xl font-semibold tracking-tight text-slate-900">{symbol}</h1>
              {etf && (
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide text-indigo-700">
                  ETF
                </span>
              )}
              {position?.name && <span className="text-base text-slate-500">{position.name}</span>}
            </div>
            {latestPrice !== undefined && (
              <div className="mt-2 flex items-baseline gap-3">
                <span className="text-2xl font-semibold text-slate-900">{formatPrice(latestPrice)}</span>
                {dayChangePct !== null && (
                  <span className={`text-lg font-medium ${pnlClass(dayChangePct)}`}>
                    {formatPct(dayChangePct, true)}
                  </span>
                )}
              </div>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setQuickTrade("BUY")}
              className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
            >
              Buy
            </button>
            <button
              type="button"
              onClick={() => setQuickTrade("SELL")}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
            >
              Sell
            </button>
          </div>
        </div>

        {!fundamentalsLoading && fundamentals && (
          <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 border-t border-slate-100 pt-4 text-sm">
            <div>
              <span className="text-slate-500">Mkt Cap</span>{" "}
              <span className="font-medium text-slate-800">
                {formatFundamental(fundamentals.market_cap ?? null, formatCompact)}
              </span>
            </div>
            <div>
              <span className="text-slate-500">P/E</span>{" "}
              <span className="font-medium text-slate-800">
                {formatFundamental(fundamentals.trailing_pe ?? null, (v) => v.toFixed(1))}
              </span>
            </div>
            <div>
              <span className="text-slate-500">P/B</span>{" "}
              <span className="font-medium text-slate-800">
                {formatFundamental(fundamentals.price_to_book ?? null, (v) => v.toFixed(1))}
              </span>
            </div>
            <div>
              <span className="text-slate-500">Div Yield</span>{" "}
              <span className="font-medium text-slate-800">
                {formatFundamental(fundamentals.dividend_yield_pct ?? null, (v) => `${v.toFixed(2)}%`)}
              </span>
            </div>
            {high52 !== null && low52 !== null && (
              <div>
                <span className="text-slate-500">52w</span>{" "}
                <span className="font-medium text-slate-800">
                  {formatPrice(low52)}–{formatPrice(high52)}
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="flex gap-1 border-b border-slate-200">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm font-medium transition ${
              tab === t.id
                ? "border-b-2 border-brand-600 text-brand-700"
                : "text-slate-500 hover:text-slate-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {priceError && <ErrorBanner message={priceError.message} />}

      {tab === "overview" && (
        <>
          {langGraph.research && symbol && (
            <HoldingsAnalysisCard symbol={symbol} accountId={accountId} />
          )}

          {research && (
            <Card title="Company Overview">
              {synopsisLoading ? (
                <Spinner />
              ) : synopsisError ? (
                <ErrorBanner message={friendlyProviderError(synopsisError.message, "Company overview is temporarily unavailable.")} />
              ) : companySynopsis ? (
                <p className="text-sm leading-relaxed text-slate-700">{companySynopsis.synopsis}</p>
              ) : (
                <p className="text-sm text-slate-400">No company overview available for {symbol}.</p>
              )}
            </Card>
          )}

          <Card title="News & Headlines">
            {newsLoading ? (
              <Spinner />
            ) : newsError ? (
              <ErrorBanner message={friendlyProviderError(newsError.message, "News is temporarily unavailable.")} />
            ) : news.length === 0 ? (
              <p className="text-sm text-slate-400">No recent headlines for {symbol} right now.</p>
            ) : (
              <ul className="space-y-3">
                {news.slice(0, 6).map((item) => (
                  <li key={item.id} className="border-b border-slate-100 pb-3 last:border-0 last:pb-0">
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm font-medium text-brand-700 hover:underline"
                    >
                      {item.title}
                    </a>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {item.publisher ?? "Unknown publisher"}
                      {item.published_at && ` · ${new Date(item.published_at).toLocaleDateString()}`}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {position && (
            <Card title="Your Position">
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
                <StatTile label="Quantity" value={formatNumber(position.quantity)} />
                <StatTile label="Avg Price" value={formatPrice(position.avg_cost)} />
                <StatTile label="Invested Value" value={formatPrice(position.invested_value)} />
                <StatTile label="Current Value" value={formatPrice(position.current_value)} />
                <StatTile
                  label="Unrealised P&L"
                  value={
                    position.unrealized_pnl !== null
                      ? `${formatPrice(position.unrealized_pnl)} (${formatPct(position.unrealized_pnl_pct ?? 0, true)})`
                      : "—"
                  }
                  valueClassName={position.unrealized_pnl !== null ? pnlClass(position.unrealized_pnl) : undefined}
                />
              </div>
            </Card>
          )}
        </>
      )}

      {tab === "historical" && (
        <Card title="Price History">
          <div className="mb-3 flex gap-2">
            {PERIODS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setPeriodDays(p.days)}
                aria-pressed={periodDays === p.days}
                className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                  periodDays === p.days
                    ? "border-brand-600 bg-brand-50 text-brand-700 shadow-sm"
                    : "border-slate-300 text-slate-600 hover:border-slate-400 hover:bg-slate-50"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          {priceLoading ? (
            <Spinner />
          ) : chartPrices.length < 2 ? (
            <p className="text-sm text-slate-400">No ingested price history yet for {symbol}.</p>
          ) : (
            <>
              <ForecastLineChart series={chartPrices} labels={chartDates} valueFormatter={formatPrice} />
              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    {PERIODS.find((p) => p.days === periodDays)?.label ?? "Selected"} return
                  </p>
                  <p className={`mt-1 text-lg font-semibold tabular-nums ${periodReturn === null ? "text-slate-400" : pnlClass(periodReturn)}`}>
                    {periodReturn === null ? "—" : formatPct(periodReturn, true)}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">First-to-last close in selected range</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Observations</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">{chartPrices.length}</p>
                  <p className="mt-1 text-xs text-slate-500">Available price points in range</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Latest history date</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
                    {latestHistoryDate ? new Date(`${latestHistoryDate}T00:00:00`).toLocaleDateString() : "—"}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Last dated observation returned by provider</p>
                </div>
              </div>
              {high52 !== null && low52 !== null && (
                <div className="mt-3 flex flex-wrap gap-3 text-sm text-slate-600">
                  <span>52-week high: <strong>{formatPrice(high52)}</strong></span>
                  <span>52-week low: <strong>{formatPrice(low52)}</strong></span>
                </div>
              )}
            </>
          )}
        </Card>
      )}

      {tab === "financials" && (
        <FinancialsPanel
          fundamentals={fundamentals}
          loading={fundamentalsLoading}
          error={fundamentalsError}
        />
      )}

      {tab === "outlook" && (
        <>
          <Card title="Future Outlook">
            <p className="mb-3 text-sm text-slate-500">
              Statistical conditions from volatility models, regime detection, and directional signals. Descriptive only — not a recommendation.
            </p>
            <Button onClick={runAnalysis} disabled={!canRunAnalysis || analysisLoading}>
              {analysisLoading ? "Running…" : analysisRun ? "Re-run Analysis" : "Generate Outlook"}
            </Button>
            {!canRunAnalysis && (
              <p className="mt-2 text-sm text-slate-400">
                Need at least {MIN_ANALYSIS_LENGTH} days of price history ({prices.length} available).
              </p>
            )}
            {analysisError && <ErrorBanner message={analysisError.message} />}
          </Card>

          {analysisRun && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <StatTile
                  label="Realized Volatility"
                  value={volData ? formatPct(volData.volatility) : "—"}
                  hint="annualized, trailing"
                />
                <StatTile
                  label="Max Drawdown"
                  value={drawdownData ? formatPct(drawdownData.max_drawdown) : "—"}
                  hint="peak-to-trough"
                />
                <StatTile
                  label="EWMA Vol Forecast"
                  value={forecastData ? formatPct(forecastData.ewma_current) : "—"}
                  hint="forward-looking"
                />
              </div>

              <Card title="Volatility Forecast">
                {forecastData ? (
                  <div className="space-y-3">
                    {forecastData.spike_warning && (
                      <ErrorBanner message={forecastData.spike_message ?? "Volatility spike detected"} />
                    )}
                    <ForecastLineChart
                      series={forecastData.rolling_series.slice(-40)}
                      forecastSeries={forecastData.garch_forecast}
                      labels={chartDates.slice(-40)}
                      color="#9333ea"
                      valueFormatter={formatPct}
                    />
                    <p className="text-xs text-slate-500">
                      GARCH persistence (α+β): {forecastData.garch.persistence.toFixed(3)}
                    </p>
                    <VolatilitySummary annualizedVolatility={forecastData.ewma_current} />
                  </div>
                ) : (
                  <p className="text-sm text-slate-400">Run the analysis to see a forecast.</p>
                )}
              </Card>

              <Card title="Regime & Trend">
                {regimeData ? (
                  <div className="space-y-3">
                    <RegimeBadge label={regimeData.current_regime.label} />
                    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                      <StatTile label="Volatility" value={formatPct(regimeData.current_regime.volatility)} />
                      <StatTile label="Drawdown" value={formatPct(regimeData.current_regime.drawdown)} />
                      <StatTile
                        label="Trend (Kalman)"
                        value={`${regimeData.kalman_trend.direction} (${regimeData.kalman_trend.current_trend.toFixed(3)})`}
                      />
                      <StatTile label="Markov State" value={regimeData.markov_switching.current_state} />
                    </div>
                    <ForecastLineChart series={regimeData.kalman_trend.level} color="#0891b2" valueFormatter={formatPrice} />
                  </div>
                ) : (
                  <p className="text-sm text-slate-400">Run the analysis to see the current regime.</p>
                )}
              </Card>

              {research && (
                <Card title="ML Directional Signal">
                  {mlData ? (
                    <MLSignalGauge
                      probabilityUp={mlData.probability_up ?? 0}
                      probabilityDown={mlData.probability_down ?? 0}
                    />
                  ) : (
                    <p className="text-sm text-slate-400">Run analysis to see ML signal.</p>
                  )}
                </Card>
              )}

              {backtestResult && (
                <Card title="Backtest Snapshot">
                  <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    <StatTile label="Hit Rate" value={formatPct(backtestResult.hit_rate ?? 0)} />
                    <StatTile
                      label="Beats Random"
                      value={backtestResult.beats_random_baseline ? "Yes" : "No"}
                    />
                    <StatTile
                      label="Beats Always-Up"
                      value={backtestResult.beats_always_up_baseline ? "Yes" : "No"}
                    />
                    <StatTile label="Trades" value={String(backtestResult.num_trades ?? "—")} />
                  </div>
                </Card>
              )}
            </>
          )}
        </>
      )}

      {quickTrade && (
        <Modal title={`${quickTrade} ${symbol}`} onClose={() => setQuickTrade(null)}>
          {accountId ? (
            <TradeForm
              key={`${symbol}-${quickTrade}`}
              accountId={accountId}
              initialSymbol={symbol}
              initialTradeType={quickTrade}
              onSubmit={handleTradeSubmit}
            />
          ) : (
            <p className="text-sm text-slate-400">Select an account from Holdings first, then try again.</p>
          )}
        </Modal>
      )}
    </div>
  );
}
