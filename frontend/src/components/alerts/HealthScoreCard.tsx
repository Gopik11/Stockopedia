interface HealthScoreCardProps {
  score: number | null;
  /** Optional explainer shown under the score (e.g. empty portfolio). */
  hint?: string | null;
}

function scoreColor(score: number): string {
  if (score >= 80) return "text-green-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

export function HealthScoreCard({ score, hint }: HealthScoreCardProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Portfolio Health Score</p>
      <p className={`mt-2 text-5xl font-bold ${score === null ? "text-slate-300" : scoreColor(score)}`}>
        {score === null ? "—" : score}
      </p>
      <p className="mt-1 text-xs text-slate-400">{score === null ? "not enough data" : "out of 100"}</p>
      {hint && <p className="mt-3 text-sm text-slate-500">{hint}</p>}
    </div>
  );
}
