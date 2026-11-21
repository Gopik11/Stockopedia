import { useState } from "react";
import { graphsApi, type HoldingsAnalysisResponse } from "../../api/graphs";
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
    case "sentiment":
      return "bg-purple-50 text-purple-700 border border-purple-200";
    case "regime":
      return "bg-indigo-50 text-indigo-700 border border-indigo-200";
    default:
      return "bg-slate-100 text-slate-700 border border-slate-200";
  }
}

export function HoldingsAnalysisCard({ symbol, accountId }: Props) {
  const [result, setResult] = useState<HoldingsAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runAnalysis() {
    setLoading(true);
    setError(null);
    try {
      const data = await graphsApi.holdingsAnalysis(symbol, accountId ?? undefined);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card title={`Intelligent Analysis — ${symbol}`}>
      <p className="mb-3 text-sm text-slate-500">
        Multi-factor view combining stored technical signals, recent price action, sentiment, and regime classification.
      </p>
      <Button onClick={runAnalysis} disabled={loading}>
        {loading ? "Analyzing…" : "Run Thorough Analysis"}
      </Button>

      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="mt-4 space-y-3">
          <p className="text-sm leading-relaxed text-slate-700">{result.summary}</p>
          <div className="flex flex-wrap gap-2">
            {result.badges.map((b, i) => (
              <span
                key={i}
                className={`rounded-full px-3 py-1 text-xs font-medium ${badgeClass(b.type)}`}
              >
                {b.label}
              </span>
            ))}
          </div>
          {result.regime_details && Object.keys(result.regime_details).length > 0 && (
            <div className="rounded border border-indigo-100 bg-indigo-50/50 p-2 text-xs text-indigo-800">
              <strong>Regime details:</strong> {JSON.stringify(result.regime_details)}
            </div>
          )}
          <p className="text-xs text-slate-400">
            Statistical conditions based on available data. Not a prediction of future prices and not investment advice.
          </p>
        </div>
      )}
    </Card>
  );
}
