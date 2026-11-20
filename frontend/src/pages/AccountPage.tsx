import { useState, type FormEvent } from "react";
import { authApi } from "../api/auth";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";

/** The signed-in user's own account: change password. Other devices are
 * signed out; this one stays signed in. */
export function AccountPage() {
  const { currentUser, refreshToken } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    if (next !== confirm) {
      setError("The new passwords don't match");
      return;
    }
    setSaving(true);
    try {
      await authApi.changePassword({ current_password: current, new_password: next, refresh_token: refreshToken });
      setSaved(true);
      setCurrent("");
      setNext("");
      setConfirm("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not change the password");
    } finally {
      setSaving(false);
    }
  }

  const input = "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
  return (
    <div className="mx-auto max-w-lg space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Account</h1>
      <Card title="Change password">
        <form onSubmit={handleSubmit} className="space-y-3">
          <p className="text-sm text-slate-500">Signed in as {currentUser?.email}.</p>
          <input type="password" autoComplete="current-password" className={input} placeholder="Current password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
          <input type="password" autoComplete="new-password" className={input} placeholder="New password" value={next} onChange={(e) => setNext(e.target.value)} required />
          <input type="password" autoComplete="new-password" className={input} placeholder="Confirm new password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required />
          <p className="text-xs text-slate-400">8–128 characters, with at least one letter and one digit. Your other devices will be signed out.</p>
          {error && <p className="text-sm text-red-600">{error}</p>}
          {saved && <p className="text-sm text-green-700">Password changed. Other sessions have been signed out.</p>}
          <Button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Change password"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
