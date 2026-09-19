import type { AICommentaryMessage } from "../../hooks/useAIStream";

export function LiveCommentaryFeed({ commentaries }: { commentaries: AICommentaryMessage[] }) {
  if (commentaries.length === 0) {
    return <p className="text-sm text-slate-400">No AI commentary yet — waiting for risk events.</p>;
  }

  return (
    <ul className="space-y-3">
      {[...commentaries].reverse().map((entry, index) => (
        <li key={index} className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
          <p className="text-slate-800">{entry.commentary}</p>
          {entry.key_insights.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs text-slate-600">
              {entry.key_insights.map((insight, i) => (
                <li key={i}>{insight}</li>
              ))}
            </ul>
          )}
          <p className="mt-2 text-xs text-slate-400">{new Date(entry.timestamp).toLocaleTimeString()}</p>
        </li>
      ))}
    </ul>
  );
}
