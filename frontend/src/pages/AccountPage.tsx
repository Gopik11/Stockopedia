import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { authApi } from "../api/auth";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";

export function AccountPage() {
  const { currentUser, org, entitlements, refreshToken } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [showPasswordForm, setShowPasswordForm] = useState(false);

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
      setShowPasswordForm(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not change the password");
    } finally {
      setSaving(false);
    }
  }

  const input = "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
  const edition = entitlements?.edition === "enterprise" ? "Enterprise" : "Mini";
  const statusLabel =
    entitlements?.status === "trialing"
      ? "Trial"
      : entitlements?.status === "past_due" || entitlements?.grace
        ? "Past due"
        : entitlements?.status ?? "—";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Account</h1>
        <Link to="/dashboard" className="text-sm text-brand-600 hover:underline">
          ← Back to workspace
        </Link>
      </div>

      <Card title="Profile">
        <dl className="space-y-2 text-sm">
          <div className="flex justify-between">
            <dt className="text-slate-500">Email</dt>
            <dd className="font-medium text-slate-900">{currentUser?.email ?? "—"}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-slate-500">Workspace</dt>
            <dd className="font-medium text-slate-900">{org?.name ?? "—"}</dd>
          </div>
          {currentUser?.is_platform_admin && (
            <div className="flex justify-between">
              <dt className="text-slate-500">Role</dt>
              <dd className="font-medium text-slate-900">Platform admin</dd>
            </div>
          )}
        </dl>
      </Card>

      <Card title="Plan">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <StatTile label="Edition" value={edition} />
          <StatTile label="Status" value={statusLabel} />
          <StatTile
            label="Access"
            value={entitlements?.access ? "Active" : "Limited"}
            valueClassName={entitlements?.access ? "text-green-600" : "text-amber-600"}
          />
        </div>
        {entitlements?.status === "trialing" && (
          <p className="mt-3 text-xs text-slate-400">
            {edition === "Enterprise"
              ? "Enterprise trial. Access is active until the trial ends."
              : "Mini trial. Upgrade from the workspace when ready."}
          </p>
        )}
      </Card>

      <Card title="Security">
        {!showPasswordForm ? (
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-600">Password</p>
            <Button variant="secondary" onClick={() => setShowPasswordForm(true)}>
              Change password
            </Button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-3">
            <p className="text-sm text-slate-500">Signed in as {currentUser?.email}.</p>
            <input
              type="password"
              autoComplete="current-password"
              className={input}
              placeholder="Current password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              required
            />
            <input
              type="password"
              autoComplete="new-password"
              className={input}
              placeholder="New password"
              value={next}
              onChange={(e) => setNext(e.target.value)}
              required
            />
            <input
              type="password"
              autoComplete="new-password"
              className={input}
              placeholder="Confirm new password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
            />
            <p className="text-xs text-slate-400">
              8–128 characters, with at least one letter and one digit. Your other devices will be signed out.
            </p>
            {error && <p className="text-sm text-red-600">{error}</p>}
            {saved && <p className="text-sm text-green-700">Password changed. Other sessions have been signed out.</p>}
            <div className="flex gap-2">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Change password"}
              </Button>
              <Button type="button" variant="secondary" onClick={() => setShowPasswordForm(false)}>
                Cancel
              </Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}
