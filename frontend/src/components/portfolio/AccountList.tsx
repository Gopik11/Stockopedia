import { useState } from "react";
import type { Account } from "../../api/types";
import { useDeleteAccount, useUpdateAccount } from "../../hooks/usePortfolio";

interface AccountListProps {
  accounts: Account[];
  selectedId: number | null;
  onDeletedSelected?: () => void;
  onChanged: () => Promise<unknown> | unknown;
}

/** Rename / delete portfolio books — closes P0.7 gap for account mutability. */
export function AccountList({ accounts, selectedId, onDeletedSelected, onChanged }: AccountListProps) {
  const { submit: updateAccount, submitting: renaming } = useUpdateAccount();
  const { submit: removeAccount, submitting: removing, error: deleteError } = useDeleteAccount();
  const [renamingId, setRenamingId] = useState<number | null>(null);
  const [renameValue, setRenameValue] = useState("");

  return (
    <>
      {deleteError && <p className="mb-2 text-sm text-red-600" role="alert">{deleteError.message}</p>}
      <ul className="mb-4 space-y-2 text-sm text-slate-700">
      {accounts.map((account) => (
        <li key={account.id} className="flex flex-wrap items-center gap-2">
          {renamingId === account.id ? (
            <>
              <input
                className="max-w-xs rounded border border-slate-300 px-2 py-1 text-sm"
                value={renameValue}
                onChange={(e) => setRenameValue(e.target.value)}
                aria-label="Account name"
              />
              <button
                type="button"
                className="text-xs font-medium text-brand-600 hover:underline"
                disabled={renaming || !renameValue.trim()}
                onClick={async () => {
                  await updateAccount(account.id, { name: renameValue.trim() });
                  setRenamingId(null);
                  await onChanged();
                }}
              >
                Save name
              </button>
              <button type="button" className="text-xs text-slate-500 hover:underline" onClick={() => setRenamingId(null)}>
                Cancel
              </button>
            </>
          ) : (
            <>
              <span>
                {account.name} <span className="text-slate-400">(#{account.id})</span>
              </span>
              <button
                type="button"
                className="text-xs font-medium text-slate-500 hover:text-brand-600"
                onClick={() => {
                  setRenamingId(account.id);
                  setRenameValue(account.name);
                }}
              >
                Rename
              </button>
              <button
                type="button"
                className="text-xs font-medium text-red-600 hover:underline"
                disabled={removing}
                aria-label={`Delete account ${account.name}`}
                onClick={async () => {
                  if (
                    !window.confirm(
                      `Delete empty account "${account.name}"? Accounts with any trade or position history cannot be deleted.`,
                    )
                  ) {
                    return;
                  }
                  await removeAccount(account.id);
                  if (selectedId === account.id) onDeletedSelected?.();
                  await onChanged();
                }}
              >
                Delete account
              </button>
            </>
          )}
        </li>
      ))}
      </ul>
    </>
  );
}
