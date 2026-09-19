import type { VolatilityResponse } from "../../api/types";
import { StatTile } from "../ui/StatTile";

export function VolatilityCard({ result }: { result: VolatilityResponse | null }) {
  return (
    <StatTile
      label={result?.annualized ? "Annualized Volatility" : "Volatility"}
      value={result ? `${(result.volatility * 100).toFixed(2)}%` : "—"}
    />
  );
}
