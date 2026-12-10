import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertsList } from "../components/alerts/AlertsList";
import { RiskDriftIndicators } from "../components/market/RiskDriftIndicators";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";
import { useRiskStream } from "../hooks/useRiskStream";
import { useAccounts, usePositionsSummary } from "../hooks/usePortfolio";
import type { Alert } from "../api/types";
import { useMarket } from "../market/MarketProvider";
import { formatNumber } from "../market/format";

// The simulated reference basket per market — mirrors the backend's
// app.streaming.market_stream.STREAM_BASKETS.
const STREAM_BASKETS: Record<string, string[]> = {
  US: ["AAPL", "MSFT", "GOOGL", "AMZN"],
  IN: ["NSE:RELIANCE", "NSE:TCS", "NSE:HDFCBANK", "NSE:INFY"],
};

export function LiveRiskMonitorPage() {
  const market = useMarket();
  const basket = STREAM_BASKETS[market.code] ?? STREAM_BASKETS.US;
  const { events, connected, error } = useRiskStream();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);
  const { summary, loading: holdingsLoading } = usePositionsSummary(resolvedAccountId ?? undefined);

  const concentration = useMemo(() => {
    const held = summary.positions.filter((p) => p.quantity > 0);
    const total = held.reduce((s, p) => s + (p.current_value || p.invested_value || 0), 0);
    if (total <= 0) return { top: [] as { symbol: string; weight: number; sector: string | null }[], maxWeight: 0, count: 0 };
    const ranked = held
      .map((p) => ({
        symbol: p.symbol,
        weight: ((p.current_value || p.invested_value || 0) / total) * 100,
        sector: p.sector ?? null,
      }))
      .sort((a, b) => b.weight - a.weight);
    return { top: ranked.slice(0, 5), maxWeight: ranked[0]?.weight ?? 0, count: held.length };
  }, [summary.positions]);

  const toAlert = (event: (typeof events)[number]): Alert => ({
    type: event.type,
    severity: event.severity,
    message: event.symbol ? `[${event.symbol}] ${event.message}` : event.message,
  });

  const factorDriftEvents = events.filter((e) => e.type === "beta_drift");
  const correlationEvents = events.filter((e) => e.type === "correlation_spike");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Live Risk Monitor</h1>
        <div className="flex flex-wrap items-center gap-3">
          <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
          <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
            {connected ? "● Live stream" : "○ Disconnected"}
          </span>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <Card title="Your book — concentration">
        {holdingsLoading ? (
          <p className="text-sm text-slate-400">Loading positions…</p>
        ) : concentration.count === 0 ? (
          <p className="text-sm text-slate-500">
            No open positions on this account. Record trades on{" "}
            <Link className="font-semibold underline" to="/holdings">
              Holdings
            </Link>{" "}
            to see concentration risk here.
          </p>
        ) : (
          <>
            <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <StatTile label="Open positions" value={String(concentration.count)} />
              <StatTile
                label="Largest weight"
                value={`${concentration.maxWeight.toFixed(1)}%`}
                hint={concentration.top[0]?.symbol}
                valueClassName={concentration.maxWeight >= 25 ? "text-amber-700" : undefined}
              />
              <StatTile
                label="Top 3 share"
                value={`${concentration.top.slice(0, 3).reduce((s, r) => s + r.weight, 0).toFixed(1)}%`}
              />
            </div>
            <ul className="divide-y divide-slate-100 text-sm">
              {concentration.top.map((row) => (
                <li key={row.symbol} className="flex items-center justify-between py-2">
                  <span>
                    <span className="font-medium text-slate-900">{row.symbol}</span>
                    {row.sector && <span className="ml-2 text-xs text-slate-400">{row.sector}</span>}
                  </span>
                  <span className="font-mono text-slate-700">{formatNumber(row.weight, { maximumFractionDigits: 1 })}%</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-slate-500">
              Weights use last market value when available, otherwise cost basis. For shock tests on this book use{" "}
              <Link className="font-semibold text-brand-700 underline" to="/predict/stress">
                Correlation & Stress
              </Link>{" "}
              or{" "}
              <Link className="font-semibold text-brand-700 underline" to="/predict/portfolio-risk">
                Predictive Portfolio Risk
              </Link>
              .
            </p>
          </>
        )}
      </Card>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
        The live feed below tracks a <strong>fixed reference basket</strong> ({basket.join(", ")}) simulated in real time
        {market.code === "IN" ? " on NSE hours (9:15–15:30 IST)" : ""} — <strong>not your account holdings</strong>. There
        is no live intraday feed for arbitrary held symbols yet. Use the concentration panel above for your book,{" "}
        <Link className="font-semibold underline" to="/holdings">
          Holdings
        </Link>{" "}
        for positions, and the stress tools linked above to shock real weights.
      </div>

      <Card title="Reference basket — drift indicators">
        <RiskDriftIndicators events={events} />
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Card title="Factor Drift Events">
          <AlertsList alerts={factorDriftEvents.map(toAlert)} />
        </Card>
        <Card title="Correlation Spike Events">
          <AlertsList alerts={correlationEvents.map(toAlert)} />
        </Card>
      </div>

      <Card title="All Alerts (Reference Stream)">
        <AlertsList alerts={[...events].reverse().map(toAlert)} />
      </Card>
    </div>
  );
}
