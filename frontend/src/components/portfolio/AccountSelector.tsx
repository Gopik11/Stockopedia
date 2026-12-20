import type { Account } from "../../api/types";

interface AccountSelectorProps {
  accounts: Account[];
  selectedId: number | null;
  onChange: (accountId: number | null) => void;
}

/**
 * Account picker. Product rule: one account per tenant.
 * - 0 accounts: renders nothing (parent shows empty state)
 * - 1 account: hidden (auto-selected by parent) or shows a quiet label
 * - >1 (legacy): shows a simple selector without an "All accounts" option
 */
export function AccountSelector({ accounts, selectedId, onChange }: AccountSelectorProps) {
  // Single-account product: hide the control when there is at most one account
  if (accounts.length <= 1) {
    if (accounts.length === 1 && selectedId !== accounts[0].id) {
      // Ensure parent has the only account selected
      onChange(accounts[0].id);
    }
    return null;
  }

  // Legacy multi-account tenants: still allow switching, but never "All accounts"
  return (
    <select
      className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
      value={selectedId ?? accounts[0]?.id ?? ""}
      onChange={(event) => {
        const value = event.target.value;
        onChange(value ? Number(value) : accounts[0]?.id ?? null);
      }}
    >
      {accounts.map((account) => (
        <option key={account.id} value={account.id}>
          {account.name} (#{account.id})
        </option>
      ))}
    </select>
  );
}
