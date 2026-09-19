export type VolatilityLevel = "calm" | "moderate" | "elevated" | "turbulent";

/**
 * Bands are a simplified, standard-market heuristic — roughly calibrated to
 * historical broad-equity volatility (a long-run annualized average in the
 * 15-20% range, "elevated" during real stress periods above 30%, "turbulent"
 * at crisis-level readings above 50%, e.g. 2008/2020). Not a scientifically
 * precise regime classification — the point is an intuitive read for a normal
 * investor, not a technical threshold.
 */
export function describeVolatilityLevel(annualizedVolatility: number): VolatilityLevel {
  if (annualizedVolatility < 0.15) return "calm";
  if (annualizedVolatility < 0.3) return "moderate";
  if (annualizedVolatility < 0.5) return "elevated";
  return "turbulent";
}

const LEVEL_COPY: Record<VolatilityLevel, { label: string; message: string; className: string }> = {
  calm: {
    label: "Calm",
    message: "Price swings have been smaller than usual — a relatively stable period.",
    className: "border-green-200 bg-green-50 text-green-800",
  },
  moderate: {
    label: "Moderate",
    message: "Day-to-day price movement is around its normal, typical range.",
    className: "border-blue-200 bg-blue-50 text-blue-800",
  },
  elevated: {
    label: "Elevated",
    message: "Price swings are larger than usual — consider sizing positions more cautiously.",
    className: "border-amber-200 bg-amber-50 text-amber-800",
  },
  turbulent: {
    label: "Turbulent",
    message:
      "Large, rapid price swings are likely right now — a higher-risk environment that calls for extra caution.",
    className: "border-red-200 bg-red-50 text-red-800",
  },
};

interface VolatilitySummaryProps {
  /** A real annualized volatility figure, e.g. 0.24 for 24%. */
  annualizedVolatility: number;
}

export function VolatilitySummary({ annualizedVolatility }: VolatilitySummaryProps) {
  const level = describeVolatilityLevel(annualizedVolatility);
  const copy = LEVEL_COPY[level];
  const pct = (annualizedVolatility * 100).toFixed(1);

  return (
    <p className={`mt-2 rounded-lg border px-3 py-2 text-sm ${copy.className}`}>
      <span className="font-semibold">
        {copy.label} ({pct}% annualized volatility)
      </span>{" "}
      — {copy.message}
    </p>
  );
}
