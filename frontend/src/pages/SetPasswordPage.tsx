import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { authApi, type PasswordTokenInfo } from "../api/auth";
import { ApiError } from "../api/client";
import { Button } from "../components/ui/Button";
import { useMarket } from "../market/MarketProvider";

/** The token arrives in the URL fragment (#token=...), which browsers never
 * send to a server. Read it once, then strip it from the address bar. */
function takeTokenFromHash(): string {
  const token = new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
  if (token) window.history.replaceState(null, "", window.location.pathname);
  return token;
}

export function SetPasswordPage() {
  const { brand_name: brand } = useMarket();
  const [token] = useState(takeTokenFromHash);
  const [info, setInfo] = useState<PasswordTokenInfo | null>(null);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(true);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (!token) {
      setError("This link is missing its token — open the full link you were given.");
      setChecking(false);
      return;
    }
    authApi
      .inspectPasswordToken(token)
      .then(setInfo)
      .catch((err) => setError(err instanceof ApiError ? err.message : "This link can't be used"))
      .finally(() => setChecking(false));
  }, [token]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("The two passwords don't match");
      return;
    }
    setSaving(true);
    try {
      await authApi.completePasswordToken(token, password);
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not set the password");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold text-slate-900">{brand}</h1>
        {checking ? (
          <p className="mt-4 text-sm text-slate-500">Checking your link…</p>
        ) : done ? (
          <div className="mt-4 space-y-4">
            <p className="text-sm text-green-700">Your password is set. Every older session has been signed out.</p>
            <Link to="/login" className="font-medium text-brand-600 underline">
              Sign in
            </Link>
          </div>
        ) : info ? (
          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <p className="text-sm text-slate-600">
              {info.purpose === "setup" ? "Choose a password for" : "Choose a new password for"}{" "}
              <strong>{info.email}</strong>. This link works once.
            </p>
            <input
              type="password"
              autoComplete="new-password"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="New password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <input
              type="password"
              autoComplete="new-password"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Confirm password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
            />
            <p className="text-xs text-slate-400">8–128 characters, with at least one letter and one digit.</p>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <Button type="submit" disabled={saving} className="w-full">
              {saving ? "Saving…" : "Set password"}
            </Button>
          </form>
        ) : (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-red-600">{error}</p>
            <p className="text-sm text-slate-500">Ask an administrator for a new link.</p>
          </div>
        )}
      </div>
    </div>
  );
}
