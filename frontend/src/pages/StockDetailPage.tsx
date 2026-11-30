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

const PERIODS = [
  { label: "1M", days: 21 },
  { label: "3M", days: 63 },
  { label: "6M", days: 126 },
  { label: "1Y", days: 252 },
  { label: "All", days: Infinity },
] as const;

type Tab = "overview" | "historical" | "financials" | "outlook";

function formatMoney(value: number): string {
  return formatNumber(value, { maximumFractionDigits: 2 });
}

function formatUsd(value: number): string {
  return formatCurrency(value, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
}

function formatCompactUsd(value: number): string {
  return formatCompactMoney(value);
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
  const { symbol = "" } = useParams<{ symbol: string }>();
  const [searchParams] = useSearchParams();
  const accountId = searchParams.get("accountId") ? Number(searchParams.get("accountId")) : null;
  const langGraph = useLangGraphAccess();
  const [tab, setTab] = useState<Tab>("overview");

  const { priceHistory, loading: priceLoading, error: priceError } = usePriceHistory(symbol);
  const prices = useMemo(() => priceHistory.points.map((p) => p.close_price), [priceHistory]);

  const research = Boolean(useMarket().features.research);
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

  const totalReturn = prices.length >= 2 ? prices[prices.length - 1] / prices[0] - 1 : null;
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

      {/* Header */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-baseline gap-3">
              <h1 className="text-3xl font-semibold tracking-tight text-slate-900">{symbol}</h1>
              {position?.name && <span className="text-base text-slate-500">{position.name}</span>}
            </div>
            {latestPrice !== undefined && (
              <div className="mt-2 flex items-baseline gap-3">
                <span className="text-2xl font-semibold text-slate-900">${latestPrice.toFixed(2)}</span>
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
                {formatFundamental(fundamentals.market_cap ?? null, formatCompactUsd)}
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
                  ${low52.toFixed(0)}–${high52.toFixed(0)}
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Tabs */}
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

      {/* Overview */}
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
                <ErrorBanner message={synopsisError.message} />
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
              <ErrorBanner message={newsError.message} />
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
                <StatTile label="Avg Price" value={position.avg_cost.toFixed(2)} />
                <StatTile label="Invested Value" value={formatMoney(position.invested_value)} />
                <StatTile label="Current Value" value={formatMoney(position.current_value)} />
                <StatTile
                  label="Unrealised P&L"
                  value={
                    position.unrealized_pnl !== null
                      ? `${formatMoney(position.unrealized_pnl)} (${formatPct(position.unrealized_pnl_pct ?? 0, true)})`
                      : "—"
                  }
                  valueClassName={position.unrealized_pnl !== null ? pnlClass(position.unrealized_pnl) : undefined}
                />
              </div>
            </Card>
          )}
        </>
      )}

      {/* Historical */}
      {tab === "historical" && (
        <Card title="Price History">
          <div className="mb-3 flex gap-2">
            {PERIODS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setPeriodDays(p.days)}
                className={`rounded-lg border px-2.5 py-1 text-xs font-medium ${
                  periodDays === p.days ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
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
              <ForecastLineChart series={chartPrices} labels={chartDates} valueFormatter={formatUsd} />
              {totalReturn !== null && (
                <p className="mt-2 text-sm text-slate-600">
                  Total return over {prices.length} trading day{prices.length === 1 ? "" : "s"}:{" "}
                  <span className={pnlClass(totalReturn)}>{formatPct(totalReturn, true)}</span>
                </p>
              )}
              {high52 !== null && low52 !== null && (
                <div className="mt-3 flex gap-6 text-sm text-slate-600">
                  <span>52-week high: <strong>${high52.toFixed(2)}</strong></span>
                  <span>52-week low: <strong>${low52.toFixed(2)}</strong></span>
                </div>
              )}
            </>
          )}
        </Card>
      )}

      {/* Financials */}
      {tab === "financials" && (
        <Card title="Fundamentals">
          {fundamentalsLoading ? (
            <Spinner />
          ) : fundamentalsError ? (
            <ErrorBanner message={fundamentalsError.message} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <StatTile label="Market Cap" value={formatFundamental(fundamentals?.market_cap ?? null, formatCompactUsd)} />
              <StatTile label="Trailing P/E" value={formatFundamental(fundamentals?.trailing_pe ?? null, (v) => v.toFixed(1))} />
              <StatTile label="Forward P/E" value={formatFundamental(fundamentals?.forward_pe ?? null, (v) => v.toFixed(1))} />
              <StatTile label="Price/Book" value={formatFundamental(fundamentals?.price_to_book ?? null, (v) => v.toFixed(1))} />
              <StatTile label="Trailing EPS" value={formatFundamental(fundamentals?.trailing_eps ?? null, formatUsd)} />
              <StatTile label="Forward EPS" value={formatFundamental(fundamentals?.forward_eps ?? null, formatUsd)} />
              <StatTile
                label="Dividend Yield"
                value={formatFundamental(fundamentals?.dividend_yield_pct ?? null, (v) => `${v.toFixed(2)}%`)}
              />
              <StatTile label="Beta" value={formatFundamental(fundamentals?.beta ?? null, (v) => v.toFixed(2))} />
            </div>
          )}
          <p className="mt-3 text-xs text-slate-400">
            Figures from market data sources. A dash means the field is not reported.
          </p>
        </Card>
      )}

      {/* Outlook */}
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
                    <ForecastLineChart series={regimeData.kalman_trend.level} color="#0891b2" valueFormatter={formatUsd} />
                  </div>
                ) : (
                  <p className="text-sm text-slate-400">Run the analysis to see the current regime.</p>
                )}
              </Card>

              {research && (
                <Card title="Directional Signal">
                  {mlData ? (
                    <div className="space-y-3">
                      <MLSignalGauge probabilityUp={mlData.probability_up ?? 0} probabilityDown={mlData.probability_down ?? 0} />
                      {mlData.anomaly_detected && (
                        <ErrorBanner message="The most recent period was flagged as a statistical anomaly." />
                      )}
                      <GroupAttributionChart data={mlData.feature_importances ?? {}} />
                    </div>
                  ) : (
                    <p className="text-sm text-slate-400">Run the analysis to see the directional signal.</p>
                  )}
                </Card>
              )}

              {backtestResult && backtestResult.sample_size > 0 && (
                <Card title="Historical Signal Accuracy">
                  <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    <StatTile label="Hit Rate" value={formatPct(backtestResult.hit_rate ?? 0)} />
                    <StatTile
                      label="Beats Random"
                      value={backtestResult.beats_random_baseline ? "Yes" : "No"}
                      valueClassName={backtestResult.beats_random_baseline ? "text-green-600" : "text-red-600"}
                    />
                    <StatTile
                      label="Beats Always-Up"
                      value={backtestResult.beats_always_up_baseline ? "Yes" : "No"}
                      valueClassName={backtestResult.beats_always_up_baseline ? "text-green-600" : "text-red-600"}
                    />
                    <StatTile label="Days Tested" value={String(backtestResult.sample_size)} />
                  </div>
                </Card>
              )}
            </>
          )}

          <p className="text-center text-xs text-slate-400">
            Descriptive statistical conditions only. Not investment advice.
          </p>
        </>
      )}

      {quickTrade && (
        <Modal title={`${quickTrade === "BUY" ? "Buy" : "Sell"} ${symbol}`} onClose={() => setQuickTrade(null)}>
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
