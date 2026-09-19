import type { SummaryResponse } from "../../api/types";

export function SummaryPanel({ summary }: { summary: SummaryResponse | null }) {
  if (!summary) {
    return (
      <p className="text-sm text-slate-400">
        Generate a summary to see AI-produced portfolio insights here.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      <p className="text-slate-800">{summary.summary}</p>
      <p className="text-xs text-slate-400">Generated {new Date(summary.generated_at).toLocaleString()}</p>
    </div>
  );
}
