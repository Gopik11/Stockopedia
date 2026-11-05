import type { DailyBriefingResponse } from "../../api/types";
import { formatDateTime } from "../../market/format";

export function DailyBriefingPanel({ briefing }: { briefing: DailyBriefingResponse | null }) {
  if (!briefing) {
    return <p className="text-sm text-slate-400">Generate a daily briefing to see it here.</p>;
  }

  return (
    <div className="space-y-3">
      <p className="text-slate-800">{briefing.briefing}</p>
      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
        {briefing.key_insights.map((insight, index) => (
          <li key={index}>{insight}</li>
        ))}
      </ul>
      <p className="text-xs text-slate-400">Generated {formatDateTime(briefing.generated_at)}</p>
    </div>
  );
}
