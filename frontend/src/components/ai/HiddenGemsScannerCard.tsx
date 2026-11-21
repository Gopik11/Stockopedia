import { useState } from "react";
import { graphsApi, type HiddenGemsResponse } from "../../api/graphs";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Spinner } from "../ui/Spinner";
import { ErrorBanner } from "../ui/ErrorBanner";

export function HiddenGemsScannerCard() {
  const [result, setResult] = useState<HiddenGemsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runScan() {
    setLoading(true);
    setError(null);
    try {
      const data = await graphsApi.hiddenGems();
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Scanner failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card title="LangGraph Hidden Gems Scanner">
      <p className="mb-3 text-sm text-slate-500">
        Loads the latest stored scan results via the analysis graph.
      </p>
      <Button onClick={runScan} disabled={loading}>
        {loading ? "Scanning…" : "Run Scanner"}
      </Button>

      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="mt-4 space-y-3">
          <p className="text-xs text-slate-400">
            {result.ranked_results.length} results from latest scan. Descriptive ranking only.
          </p>
          <ul className="space-y-2 text-sm">
            {result.ranked_results.slice(0, 10).map((r, i) => (
              <li key={i} className="rounded border border-slate-200 p-2">
                <span className="font-medium">{r.symbol}</span>
                {r.name && <span className="text-slate-500"> — {r.name}</span>}
                <span className="ml-2 text-slate-700">Score: {r.score}</span>
                {r.label && <span className="ml-2 text-xs text-slate-500">({r.label})</span>}
              </li>
            ))}
          </ul>
          {result.explanations.length > 0 && (
            <details className="text-xs text-slate-500">
              <summary className="cursor-pointer">Explanations</summary>
              <ul className="mt-1 list-disc space-y-1 pl-4">
                {result.explanations.slice(0, 5).map((ex, i) => (
                  <li key={i}>{ex}</li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </Card>
  );
}
