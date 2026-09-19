import { AlertsList } from "../components/alerts/AlertsList";
import { RiskDriftIndicators } from "../components/market/RiskDriftIndicators";
import { Card } from "../components/ui/Card";
import { useRiskStream } from "../hooks/useRiskStream";
import type { Alert } from "../api/types";

export function LiveRiskMonitorPage() {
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
