import type { Account } from "../../api/types";

interface AccountSelectorProps {
  accounts: Account[];
  selectedId: number | null;
  onChange: (accountId: number | null) => void;
  /** When true (Mini), only the primary book is offered — no "All accounts". */
  singleAccount?: boolean;
}

export function AccountSelector({
  accounts,
  selectedId,
  onChange,
  singleAccount = false,
}: AccountSelectorProps) {
  // Primary = lowest id (auto-provisioned book). Extra legacy books stay in the
  // DB until cleaned up, but Mini must not surface them in the switcher.
  const visible = singleAccount
    ? accounts.length > 0
      ? [accounts.slice().sort((a, b) => a.id - b.id)[0]]
      : []
    : accounts;

  if (singleAccount && visible.length === 1) {
    const only = visible[0];
    return (
      <p className="text-sm text-slate-500">
        {only.name} <span className="text-slate-400">(#{only.id})</span>
      </p>
    );
  }

  return (
    <select
      className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
      value={selectedId ?? ""}
      onChange={(event) => onChange(event.target.value ? Number(event.target.value) : null)}
    >
      {!singleAccount && <option value="">All accounts</option>}
      {visible.map((account) => (
        <option key={account.id} value={account.id}>
          {account.name} (#{account.id})
        </option>
      ))}
    </select>
  );
}
