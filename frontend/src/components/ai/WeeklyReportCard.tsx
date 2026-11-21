import { useState } from "react";
import { graphsApi, type WeeklyReportResponse } from "../../api/graphs";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Spinner } from "../ui/Spinner";
import { ErrorBanner } from "../ui/ErrorBanner";

interface Props {
  accountId: number | null;
}

export function WeeklyReportCard({ accountId }: Props) {
  const [result, setResult] = useState<WeeklyReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    if (!accountId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await graphsApi.weeklyReport(accountId);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Report generation failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card title="LangGraph Weekly Report">
      <p className="mb-3 text-sm text-slate-500">
        Generates a grounded narrative from portfolio metrics.
      </p>
      <Button onClick={generate} disabled={loading || !accountId}>
        {loading ? "Generating…" : "Generate Report"}
      </Button>
      {!accountId && <p className="mt-2 text-xs text-slate-400">Select an account first.</p>}

      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="mt-4">
          <p className="whitespace-pre-wrap text-sm text-slate-700">{result.narrative}</p>
          <p className="mt-2 text-xs text-slate-400">Descriptive summary only — not investment advice.</p>
        </div>
      )}
    </Card>
  );
}
