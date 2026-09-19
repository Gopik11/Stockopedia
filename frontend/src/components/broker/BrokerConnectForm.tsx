import { useState, type FormEvent } from "react";
import { Button } from "../ui/Button";
import type { BrokerCredentialsInput } from "../../api/types";

interface BrokerConnectFormProps {
  onConnect: (credentials: BrokerCredentialsInput) => Promise<unknown>;
}

export function BrokerConnectForm({ onConnect }: BrokerConnectFormProps) {
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [baseUrl, setBaseUrl] = useState("https://paper-api.alpaca.markets");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onConnect({ api_key: apiKey, api_secret: apiSecret, base_url: baseUrl });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect broker");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          API Key
        </label>
        <input
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          required
        />
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          API Secret
        </label>
        <input
          type="password"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          value={apiSecret}
          onChange={(e) => setApiSecret(e.target.value)}
          required
        />
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
          Base URL
        </label>
        <input
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          value={baseUrl}
          onChange={(e) => setBaseUrl(e.target.value)}
        />
      </div>
      <Button type="submit" disabled={submitting}>
        {submitting ? "Connecting…" : "Connect Broker"}
      </Button>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  );
}
