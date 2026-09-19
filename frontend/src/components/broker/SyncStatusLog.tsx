import type { SyncPositionsResult, SyncTradesResult } from "../../api/types";

interface SyncStatusLogProps {
  positionsResult: SyncPositionsResult | null;
  tradesResult: SyncTradesResult | null;
}

export function SyncStatusLog({ positionsResult, tradesResult }: SyncStatusLogProps) {
  if (!positionsResult && !tradesResult) {
    return <p className="text-sm text-slate-400">No sync run yet.</p>;
  }

  return (
    <div className="space-y-4 text-sm">
      {positionsResult && (
        <div>
          <p className="font-medium text-slate-700">
            Positions: {positionsResult.synced.length} synced, {positionsResult.errors.length} error(s)
          </p>
          {positionsResult.errors.map((message, index) => (
            <p key={index} className="text-red-600">
              {message}
            </p>
          ))}
        </div>
      )}
      {tradesResult && (
        <div>
          <p className="font-medium text-slate-700">
            Trades: {tradesResult.synced.length} synced, {tradesResult.errors.length} error(s)
          </p>
          {tradesResult.errors.map((message, index) => (
            <p key={index} className="text-red-600">
              {message}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
