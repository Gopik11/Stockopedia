import type { Alert } from "../../api/types";

const severityStyles: Record<Alert["severity"], string> = {
  info: "border-blue-200 bg-blue-50 text-blue-700",
  warning: "border-amber-200 bg-amber-50 text-amber-700",
  critical: "border-red-200 bg-red-50 text-red-700",
};

export function AlertsList({ alerts }: { alerts: Alert[] }) {
  if (alerts.length === 0) {
    return <p className="text-sm text-slate-400">No active alerts.</p>;
  }

  return (
    <ul className="space-y-2">
      {alerts.map((alert, index) => (
        <li
          key={`${alert.type}-${index}`}
          className={`rounded-lg border px-4 py-2 text-sm ${severityStyles[alert.severity]}`}
        >
          <span className="mr-2 font-semibold uppercase">{alert.severity}</span>
          {alert.message}
        </li>
      ))}
    </ul>
  );
}
