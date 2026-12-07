import { Link } from "react-router-dom";
import { AlertsList } from "../components/alerts/AlertsList";
import { RiskDriftIndicators } from "../components/market/RiskDriftIndicators";
import { Card } from "../components/ui/Card";
import { useRiskStream } from "../hooks/useRiskStream";
import type { Alert } from "../api/types";
import { useMarket } from "../market/MarketProvider";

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

  const toAlert = (event: (typeof events)[number]): Alert => ({
    type: event.type,
    severity: event.severity,
    message: event.symbol ? `[${event.symbol}] ${event.message}` : event.message,
  });

  const factorDriftEvents = events.filter((e) => e.type === "beta_drift");
  const correlationEvents = events.filter((e) => e.type === "correlation_spike");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Live Risk Monitor</h1>
        <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
          {connected ? "● Live" : "○ Disconnected"}
        </span>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
        This stream tracks a <strong>fixed reference basket</strong> ({basket.join(", ")}) simulated in real time
        {market.code === "IN" ? " on NSE hours (9:15–15:30 IST)" : ""} —{" "}
        <strong>not your account holdings</strong>. There is no live intraday feed for arbitrary held symbols yet.
        Use <Link className="font-semibold underline" to="/holdings">Holdings</Link> for end-of-day positions and{" "}
        <Link className="font-semibold underline" to="/predict/stress">Correlation & Stress</Link> to shock your real
        book.
      </div>

      <Card title="Drift Indicators">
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

      <Card title="All Alerts (Live Feed)">
        <AlertsList alerts={[...events].reverse().map(toAlert)} />
      </Card>
    </div>
  );
}
