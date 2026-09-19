import { PriceTicker } from "../components/market/PriceTicker";
import { LiveLineChart } from "../components/market/LiveLineChart";
import { RiskDriftIndicators } from "../components/market/RiskDriftIndicators";
import { Card } from "../components/ui/Card";
import { useMarketStream } from "../hooks/useMarketStream";
import { useRiskStream } from "../hooks/useRiskStream";

export function LiveMarketPage() {
  const { prices, history, meta, connected: marketConnected, error: marketError } = useMarketStream();
  const { events, connected: riskConnected } = useRiskStream();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Live Market</h1>
        <span className={`text-xs font-medium ${marketConnected ? "text-green-600" : "text-red-600"}`}>
          {marketConnected ? "● Live" : "○ Disconnected"}
        </span>
      </div>

      {marketError && <p className="text-sm text-red-600">{marketError}</p>}

      <Card title="Live Prices">
        <PriceTicker prices={prices} meta={meta} />
      </Card>

      <Card title="Risk Drift">
        <p className="mb-2 text-xs text-slate-400">
          {riskConnected ? "Connected to risk stream." : "Connecting to risk stream…"}
        </p>
        <RiskDriftIndicators events={events} />
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {Object.entries(history).map(([symbol, points]) => (
          <Card key={symbol}>
            <LiveLineChart symbol={symbol} points={points} />
          </Card>
        ))}
      </div>
    </div>
  );
}
