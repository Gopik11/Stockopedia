import { useState } from "react";
import { graphsApi, type FocusAnalysisResponse } from "../../api/graphs";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Spinner } from "../ui/Spinner";
import { ErrorBanner } from "../ui/ErrorBanner";

interface Props {
  symbol: string;
  accountId?: number | null;
}

function badgeClass(type: string): string {
  switch (type) {
    case "direction":
      return "bg-blue-50 text-blue-700 border border-blue-200";
    case "volatility":
      return "bg-amber-50 text-amber-700 border border-amber-200";
    case "return":
      return "bg-green-50 text-green-700 border border-green-200";
    case "momentum":
    case "trend":
      return "bg-sky-50 text-sky-700 border border-sky-200";
    case "regime":
      return "bg-indigo-50 text-indigo-700 border border-indigo-200";
    case "sentiment":
      return "bg-purple-50 text-purple-700 border border-purple-200";
    default:
      return "bg-slate-100 text-slate-700 border border-slate-200";
  }
}

export function HoldingsAnalysisCard({ symbol, accountId }: Props) {
  const [result, setResult] = useState<FocusAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runAnalysis() {
    setLoading(true);
    setError(null);
    try {
      // Prefer the richer Focus Analysis endpoint
      const data = await graphsApi.focusAnalysis(symbol, accountId ?? undefined);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card title={`Focus Analysis — ${symbol}`}>
      <Button onClick={runAnalysis} disabled={loading || !symbol.trim()}>
        {loading ? "Analyzing…" : "Run Analysis"}
      </Button>

      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="mt-4 space-y-3">
          <p className="text-sm text-slate-700 leading-relaxed">{result.narrative}</p>

          {typeof result.confidence === "number" && (
            <p className="text-xs text-slate-500">
              Confidence: {(result.confidence * 100).toFixed(0)}%
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            {result.badges?.map((b, i) => (
              <span
                key={i}
                className={`rounded-full px-3 py-1 text-xs font-medium ${badgeClass(b.type)}`}
              >
                {b.label}
              </span>
            ))}
          </div>

          {result.regime_details && (
            <dl className="grid grid-cols-2 gap-x-4 gap-y-1 rounded border border-indigo-100 bg-indigo-50/50 p-3 text-xs text-indigo-900 sm:grid-cols-3">
              <div className="col-span-2 sm:col-span-3">
                <dt className="font-medium">Own price regime</dt>
                <dd>
                  {result.regime_details.label}: {result.regime_details.description}
                </dd>
              </div>
              <div>
                <dt className="text-indigo-600">20-session return</dt>
                <dd>{result.regime_details.return_20d_pct.toFixed(1)}%</dd>
              </div>
              <div>
                <dt className="text-indigo-600">Deepest dip (20 sessions)</dt>
                <dd>{result.regime_details.max_drawdown_20d_pct.toFixed(1)}%</dd>
              </div>
              <div>
                <dt className="text-indigo-600">Volatility vs usual</dt>
                <dd>{result.regime_details.volatility_ratio.toFixed(2)}×</dd>
              </div>
              <div>
                <dt className="text-indigo-600">Volatility state</dt>
                <dd>{result.regime_details.volatility_state}</dd>
              </div>
              <div>
                <dt className="text-indigo-600">Kalman trend</dt>
                <dd>{result.regime_details.kalman_direction}</dd>
              </div>
              <div>
                <dt className="text-indigo-600">Sessions used</dt>
                <dd>{result.regime_details.sessions_used}</dd>
              </div>
            </dl>
          )}

          {result.portfolio_context?.note && (
            <p className="text-xs text-slate-600 bg-slate-50 rounded p-2">
              {result.portfolio_context.note}
            </p>
          )}

          {result.limitations && result.limitations.length > 0 && (
            <ul className="text-xs text-slate-500 list-disc pl-4 space-y-0.5">
              {result.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          )}

          <p className="text-xs text-slate-400">
            Descriptive conditions from available data — not a prediction of future prices and not investment advice.
          </p>
        </div>
      )}
    </Card>
  );
}
