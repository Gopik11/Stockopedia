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
import { TradeForm, type TradeFormValues } from "../components/portfolio/TradeForm";
import { useFundamentals, useNews, usePriceHistory } from "../hooks/useMarketData";
import { useCompanySynopsis } from "../hooks/useAi";
import { usePositionsSummary, useCreateTrade } from "../hooks/usePortfolio";
import { useVolatility, useDrawdown } from "../hooks/useAnalytics";
import { useVolatilityForecast, useRegimeDetection, useMLSignals } from "../hooks/usePredictive";
import { useBacktest } from "../hooks/useBacktest";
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

  const { priceHistory, loading: priceLoading, error: priceError } = usePriceHistory(symbol);
  const prices = useMemo(() => priceHistory.points.map((p) => p.close_price), [priceHistory]);

  // Research (ML direction, AI company write-up) is off on markets without it.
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

  const { data: volData, loading: volLoading, error: volError, compute: computeVolatility } = useVolatility();
  const { data: drawdownData, loading: drawdownLoading, error: drawdownError, compute: computeDrawdown } = useDrawdown();
  const { data: forecastData, loading: forecastLoading, error: forecastError, compute: computeForecast } = useVolatilityForecast();
  const { data: regimeData, loading: regimeLoading, error: regimeError, compute: computeRegime } = useRegimeDetection();
  const { data: mlData, loading: mlLoading, error: mlError, compute: computeML } = useMLSignals();
  const { results: backtestResults, runningBacktest, runBacktest } = useBacktest();
  const backtestResult = backtestResults.find((r) => r.symbol === symbol) ?? null;
  const [feeBps, setFeeBps] = useState(0);
  const [slippageBps, setSlippageBps] = useState(0);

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
    const trade = await submit({
      account_id: values.accountId,
      symbol: values.symbol,
      trade_type: values.tradeType,
      quantity: values.quantity,
      price: values.price,
      fee: values.fee,
      trade_date: values.tradeDate,
    });
    setQuickTrade(null);
    return trade;
  }

  const latestPrice = position?.has_price_data ? position.last_price! : prices[prices.length - 1];
  const dayChangePct = position?.day_change_pct ?? null;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/holdings" className="text-sm text-brand-600 underline">
          ← Back to Holdings
        </Link>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">{symbol}</h1>
          {position && <p className="text-sm text-slate-500">{position.name}</p>}
        </div>
        <div className="flex items-center gap-3">
          {latestPrice !== undefined && (
            <div className="text-right">
              <p className="text-xl font-semibold text-slate-900">${latestPrice.toFixed(2)}</p>
              {dayChangePct !== null && (
                <p className={`text-sm ${pnlClass(dayChangePct)}`}>{formatPct(dayChangePct, true)} today</p>
              )}
            </div>
          )}
          <button
            type="button"
            onClick={() => setQuickTrade("BUY")}
            className="rounded-md bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700"
          >
            Buy
          </button>
          <button
            type="button"
            onClick={() => setQuickTrade("SELL")}
            className="rounded-md bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700"
          >
            Sell
          </button>
        </div>
      </div>

      {priceError && <ErrorBanner message={priceError.message} />}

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

      <Card title="Fundamentals">
        {fundamentalsLoading ? (
          <Spinner />
        ) : fundamentalsError ? (
          <ErrorBanner message={fundamentalsError.message} />
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            <StatTile label="Market Cap" value={formatFundamental(fundamentals?.market_cap ?? null, formatCompactUsd)} />
            <StatTile label="Trailing P/E" value={formatFundamental(fundamentals?.trailing_pe ?? null, (v) => v.toFixed(1))} />
            <StatTile label="Price/Book" value={formatFundamental(fundamentals?.price_to_book ?? null, (v) => v.toFixed(1))} />
            <StatTile label="Trailing EPS" value={formatFundamental(fundamentals?.trailing_eps ?? null, formatUsd)} />
            <StatTile
              label="Dividend Yield"
              value={formatFundamental(fundamentals?.dividend_yield_pct ?? null, (v) => `${v.toFixed(2)}%`)}
            />
          </div>
        )}
        <p className="mt-3 text-xs text-slate-400">
          Real figures from Yahoo Finance — a dash means Yahoo doesn't report that field for this symbol, not zero.
        </p>
      </Card>

      <Card title="News">
        {newsLoading ? (
          <Spinner />
        ) : newsError ? (
          <ErrorBanner message={newsError.message} />
        ) : news.length === 0 ? (
          <p className="text-sm text-slate-400">No recent headlines for {symbol} right now.</p>
        ) : (
          <ul className="space-y-3">
            {news.map((item) => (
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
        <p className="mt-3 text-xs text-slate-400">
          Real headlines from Yahoo Finance — no sentiment score or summarization, just the article and its source.
        </p>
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

      <Card title="Technical Chart — Real Ingested Price History">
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
                Total return over {prices.length} ingested trading day{prices.length === 1 ? "" : "s"}:{" "}
                <span className={pnlClass(totalReturn)}>{formatPct(totalReturn, true)}</span>
              </p>
            )}
          </>
        )}
      </Card>

      <Card title="Past Performance & Future Predictions">
        <p className="mb-3 text-sm text-slate-500">
          Runs the same real GARCH/EGARCH volatility model, regime classifier, and ML direction signal used
          elsewhere in this app — trained fresh on {symbol}'s real ingested price history, not a canned demo.
        </p>
        <Button onClick={runAnalysis} disabled={!canRunAnalysis || analysisLoading}>
          {analysisLoading ? "Running…" : "Run Full Analysis"}
        </Button>
        {!canRunAnalysis && (
          <p className="mt-2 text-sm text-slate-400">
            Need at least {MIN_ANALYSIS_LENGTH} days of ingested price history ({prices.length} available).
          </p>
        )}
        {analysisError && <ErrorBanner message={analysisError.message} />}
      </Card>

      {analysisRun && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StatTile
              label="Realized Volatility (annualized)"
              value={volData ? formatPct(volData.volatility) : "—"}
              hint="past — trailing realized"
            />
            <StatTile
              label="Max Drawdown"
              value={drawdownData ? formatPct(drawdownData.max_drawdown) : "—"}
              hint="past — worst peak-to-trough"
            />
            <StatTile
              label="EWMA Volatility Forecast"
              value={forecastData ? formatPct(forecastData.ewma_current) : "—"}
              hint="forward-looking"
            />
          </div>

          <Card title="Volatility Forecast (GARCH / EGARCH)">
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
                  GARCH persistence (α+β): {forecastData.garch.persistence.toFixed(3)} — closer to 1 means
                  volatility shocks decay slowly.
                </p>
                <VolatilitySummary annualizedVolatility={forecastData.ewma_current} />
              </div>
            ) : (
              <p className="text-sm text-slate-400">Run the analysis above to see a forecast.</p>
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
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                  Kalman-Smoothed Price Trend
                </p>
                <ForecastLineChart series={regimeData.kalman_trend.level} color="#0891b2" valueFormatter={formatUsd} />
              </div>
            ) : (
              <p className="text-sm text-slate-400">Run the analysis above to see the current regime.</p>
            )}
          </Card>

          {research && (
            <Card title="ML Direction Signal">
              {mlData ? (
                <div className="space-y-3">
                  <p className="text-xs text-amber-700">
                    Legacy per-request model: refit on this request, accuracy is in-sample, no walk-forward validation.
                    See ML Signals for the walk-forward research score.
                  </p>
                  <MLSignalGauge probabilityUp={mlData.probability_up ?? 0} probabilityDown={mlData.probability_down ?? 0} />
                  {mlData.anomaly_detected && (
                    <ErrorBanner message="The most recent period was flagged as a statistical anomaly." />
                  )}
                  <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                    Feature Importances
                  </p>
                  <GroupAttributionChart data={mlData.feature_importances ?? {}} />
                </div>
              ) : (
                <p className="text-sm text-slate-400">Run the analysis above to see the ML signal.</p>
              )}
            </Card>
          )}
        </>
      )}

      <Card title="Backtested Model Accuracy">
        <p className="mb-3 text-sm text-slate-500">
          The ML direction signal's real, walk-forward-backtested historical hit rate for {symbol} — see the
          backend README's backtesting design notes for what "walk-forward" means and why it matters.
        </p>
        {backtestResult && backtestResult.sample_size > 0 ? (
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
            {backtestResult.mean_daily_strategy_return_net_of_costs !== null && (
              <>
                <StatTile
                  label="Net of Costs"
                  value={formatPct(backtestResult.mean_daily_strategy_return_net_of_costs, true)}
                  valueClassName={pnlClass(backtestResult.mean_daily_strategy_return_net_of_costs)}
                />
                <StatTile label="Trades" value={String(backtestResult.num_trades ?? 0)} />
              </>
            )}
          </div>
        ) : (
          <p className="text-sm text-slate-400">
            {backtestResult?.reason ?? "No backtest has been run for this symbol yet."}
          </p>
        )}
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="text-xs text-slate-500">
            Fee (bps)
            <input
              type="number"
              min={0}
              step={0.5}
              className="mt-1 block w-24 rounded-lg border border-slate-300 px-2 py-1 text-sm"
              value={feeBps}
              onChange={(e) => setFeeBps(Number(e.target.value))}
            />
          </label>
          <label className="text-xs text-slate-500">
            Slippage (bps)
            <input
              type="number"
              min={0}
              step={0.5}
              className="mt-1 block w-24 rounded-lg border border-slate-300 px-2 py-1 text-sm"
              value={slippageBps}
              onChange={(e) => setSlippageBps(Number(e.target.value))}
            />
          </label>
          <Button
            onClick={() => runBacktest([symbol], feeBps, slippageBps)}
            disabled={runningBacktest || !canRunAnalysis}
          >
            {runningBacktest ? "Running…" : "Run Backtest"}
          </Button>
        </div>
      </Card>

      <Card title="Deeper Analysis">
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>
            <Link to="/predict/volatility" className="text-brand-600 underline">
              Full Volatility Forecast
            </Link>
          </li>
          <li>
            <Link to="/predict/regime" className="text-brand-600 underline">
              Full Regime Detection
            </Link>
          </li>
          {research && (
            <li>
              <Link to="/predict/signals" className="text-brand-600 underline">
                Full ML Signals
              </Link>
            </li>
          )}
        </ul>
      </Card>

      {quickTrade && accountId && (
        <Modal title={`${quickTrade === "BUY" ? "Buy" : "Sell"} ${symbol}`} onClose={() => setQuickTrade(null)}>
          <TradeForm
            key={quickTrade}
            accountId={accountId}
            initialSymbol={symbol}
            initialTradeType={quickTrade}
            onSubmit={handleTradeSubmit}
          />
        </Modal>
      )}
      {quickTrade && !accountId && (
        <Modal title={`${quickTrade === "BUY" ? "Buy" : "Sell"} ${symbol}`} onClose={() => setQuickTrade(null)}>
          <p className="text-sm text-slate-400">
            Open this page from Holdings with an account selected to record a trade here.
          </p>
        </Modal>
      )}
    </div>
  );
}
