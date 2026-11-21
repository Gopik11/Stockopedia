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
    <Card title={`LangGraph Analysis — ${symbol}`}>
      <Button onClick={runAnalysis} disabled={loading}>
        {loading ? "Analyzing…" : "Run Analysis"}
      </Button>

      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="mt-4 space-y-3">
          <p className="text-sm text-slate-700">{result.summary}</p>
          <div className="flex flex-wrap gap-2">
            {result.badges.map((b, i) => (
              <span
                key={i}
                className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700"
              >
                {b.label}
              </span>
            ))}
          </div>
          <p className="text-xs text-slate-400">Descriptive conditions only — not investment advice.</p>
        </div>
      )}
    </Card>
  );
}
