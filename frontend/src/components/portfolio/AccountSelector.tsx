import type { Account } from "../../api/types";

interface AccountSelectorProps {
  accounts: Account[];
  selectedId: number | null;
  onChange: (accountId: number | null) => void;
}

export function AccountSelector({ accounts, selectedId, onChange }: AccountSelectorProps) {
  return (
    <select
      className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
      value={selectedId ?? ""}
      onChange={(event) => onChange(event.target.value ? Number(event.target.value) : null)}
    >
      <option value="">All accounts</option>
      {accounts.map((account) => (
        <option key={account.id} value={account.id}>
          {account.name} (#{account.id})
        </option>
      ))}
    </select>
  );
}
