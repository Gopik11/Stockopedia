import type { StreamRiskEvent } from "../../api/types";

function badgeColor(severity: StreamRiskEvent["severity"]): string {
  if (severity === "critical") return "bg-red-100 text-red-700";
  if (severity === "warning") return "bg-amber-100 text-amber-700";
  return "bg-blue-100 text-blue-700";
}

export function RiskDriftIndicators({ events }: { events: StreamRiskEvent[] }) {
  const latestByType = new Map<string, StreamRiskEvent>();
  for (const event of events) {
    latestByType.set(event.type, event);
  }

  if (latestByType.size === 0) {
    return <p className="text-sm text-slate-400">No drift signals yet.</p>;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {Array.from(latestByType.values()).map((event) => (
        <span
          key={event.type}
          className={`rounded-full px-3 py-1 text-xs font-medium ${badgeColor(event.severity)}`}
        >
          {event.type.replace("_", " ")}
          {event.symbol ? ` · ${event.symbol}` : ""}
        </span>
      ))}
    </div>
  );
}
