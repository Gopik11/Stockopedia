import { useState, type FormEvent } from "react";
import type { Account, LotMethod, RegistrationType } from "../../api/types";
import { ApiError } from "../../api/client";
import { Button } from "../ui/Button";
import { useMarket } from "../../market/MarketProvider";

interface CreateAccountFormProps {
  onCreate: (name: string, registrationType: RegistrationType, lotMethod: LotMethod) => Promise<Account>;
}

const US_REGISTRATION_TYPES: { value: RegistrationType; label: string }[] = [
  { value: "taxable", label: "Taxable" },
  { value: "ira_traditional", label: "Traditional IRA" },
  { value: "ira_roth", label: "Roth IRA" },
  { value: "401k", label: "401(k)" },
  { value: "other", label: "Other" },
];

const INDIA_REGISTRATION_TYPES: { value: RegistrationType; label: string }[] = [
  { value: "taxable", label: "Individual" },
  { value: "joint", label: "Joint" },
  { value: "huf", label: "HUF" },
  { value: "nri_nre", label: "NRI (NRE)" },
  { value: "nri_nro", label: "NRI (NRO)" },
  { value: "other", label: "Other" },
];

export function CreateAccountForm({ onCreate }: CreateAccountFormProps) {
  const india = useMarket().code === "IN";
  const registrationTypes = india ? INDIA_REGISTRATION_TYPES : US_REGISTRATION_TYPES;
  const [name, setName] = useState("");
  const [registrationType, setRegistrationType] = useState<RegistrationType>("taxable");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      // spec_id isn't implemented yet (FIFO is the only engine this pass
      // supports) — the field is stored for a future lot-selection UI, so
      // every account created here defaults to fifo.
      await onCreate(name.trim(), registrationType, "fifo");
      setName("");
      setRegistrationType("taxable");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create account");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-3">
      <input
        className="w-full max-w-xs rounded-lg border border-slate-300 px-3 py-2 text-sm"
        placeholder={india ? "Account name (e.g. Family demat)" : "Account name (e.g. Roth IRA)"}
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />
      <select
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        value={registrationType}
        onChange={(e) => setRegistrationType(e.target.value as RegistrationType)}
      >
        {registrationTypes.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      <Button type="submit" variant="secondary" disabled={submitting}>
        {submitting ? "Creating…" : "Create Account"}
      </Button>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  );
}
