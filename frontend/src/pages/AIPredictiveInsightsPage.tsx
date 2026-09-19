import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { usePredictiveInsights } from "../hooks/useAi";

export function AIPredictiveInsightsPage() {
  const { data, loading, error, generate } = usePredictiveInsights();

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">AI Predictive Insights</h1>

      <Card title="Actionable Insights">
        <p className="mb-3 text-sm text-slate-500">
          Maps predictive signals — volatility spikes, regime labels, factor drift, correlation spikes,
          ML direction probability, and expected drawdown — into plain-language recommended actions. This
          demo submits illustrative sample figures — wire in the real outputs from the Volatility, Regime,
          Factor, Correlation &amp; Stress, and ML Signals pages above as they become available in a shared
          store.
        </p>
        <Button
          onClick={() =>
            generate({
              volatility_spike_warning: true,
              volatility_spike_message: "1.8x the recent median",
              regime_label: "risk-off",
              beta_drift_warnings: [{ symbol: "AAPL", factor: "market", drift_score: 2.1 }],
              correlation_spike_warnings: [{ symbol_a: "AAPL", symbol_b: "MSFT" }],
              probability_down: 0.68,
              expected_drawdown: -0.18,
              concentrated_symbol: "AAPL",
              concentrated_weight: 0.35,
            })
          }
          disabled={loading}
        >
          {loading ? "Generating…" : "Generate Insights"}
        </Button>
        {error && <ErrorBanner message={error.message} />}

        {data ? (
          <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-slate-700">
            {data.insights.map((insight, index) => (
              <li key={index}>{insight}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-sm text-slate-400">Generate insights to see actionable recommendations here.</p>
        )}
      </Card>
    </div>
  );
}
