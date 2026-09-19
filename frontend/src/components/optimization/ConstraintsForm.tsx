import type { OptimizationObjective } from "../../api/types";

export interface ConstraintsFormValues {
  objective: OptimizationObjective;
  maxWeight: number;
  riskFreeRate: number;
  sectorCapsText: string;
}

interface ConstraintsFormProps {
  values: ConstraintsFormValues;
  onChange: (values: ConstraintsFormValues) => void;
}

export function ConstraintsForm({ values, onChange }: ConstraintsFormProps) {
  return (
    <div className="space-y-4">
      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Objective
        </label>
        <select
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          value={values.objective}
          onChange={(e) => onChange({ ...values, objective: e.target.value as OptimizationObjective })}
        >
          <option value="min_variance">Minimum Variance</option>
          <option value="max_sharpe">Maximum Sharpe</option>
          <option value="risk_parity">Risk Parity</option>
        </select>
      </div>

      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Max Weight per Position: {(values.maxWeight * 100).toFixed(0)}%
        </label>
        <input
          type="range"
          min={0.05}
          max={1}
          step={0.05}
          value={values.maxWeight}
          onChange={(e) => onChange({ ...values, maxWeight: Number(e.target.value) })}
          className="w-full"
        />
      </div>

      {values.objective === "max_sharpe" && (
        <div>
          <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
            Risk-Free Rate: {(values.riskFreeRate * 100).toFixed(2)}%
          </label>
          <input
            type="range"
            min={0}
            max={0.1}
            step={0.005}
            value={values.riskFreeRate}
            onChange={(e) => onChange({ ...values, riskFreeRate: Number(e.target.value) })}
            className="w-full"
          />
        </div>
      )}

      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Sector Caps (e.g. Technology:0.4, Bonds:0.6)
        </label>
        <input
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          value={values.sectorCapsText}
          onChange={(e) => onChange({ ...values, sectorCapsText: e.target.value })}
        />
      </div>
    </div>
  );
}
