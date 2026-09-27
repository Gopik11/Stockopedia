import { useState, type FormEvent } from "react";
import type { Account } from "../../api/types";
import { ApiError } from "../../api/client";
import { Button } from "../ui/Button";

interface CreateAccountFormProps {
  onCreate: (name: string) => Promise<Account>;
}

export function CreateAccountForm({ onCreate }: CreateAccountFormProps) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onCreate(name.trim());
      setName("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create account");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex items-center gap-3">
      <input
        className="w-full max-w-xs rounded-lg border border-slate-300 px-3 py-2 text-sm"
        placeholder="Account name (e.g. Roth IRA)"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />
      <Button type="submit" variant="secondary" disabled={submitting}>
        {submitting ? "Creating…" : "Create Account"}
      </Button>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  );
}
