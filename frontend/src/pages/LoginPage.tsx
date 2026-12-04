import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { writeStoredAuth, type StoredAuth } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useMarket } from "../market/MarketProvider";

function tryConsumeApexHandoff(): boolean {
  const params = new URLSearchParams(window.location.search);
  if (params.get("nq_handoff") !== "1") return false;
  const raw = window.location.hash.replace(/^#/, "");
  if (!raw) return false;
  try {
    const json = decodeURIComponent(escape(atob(raw)));
    const data = JSON.parse(json) as Partial<StoredAuth>;
    if (!data.access_token || !data.refresh_token) return false;
    writeStoredAuth({
      access_token: data.access_token,
      refresh_token: data.refresh_token,
      user: data.user ?? null,
      org: data.org ?? null,
      entitlements: data.entitlements ?? null,
    });
    window.history.replaceState(null, "", "/dashboard");
    return true;
  } catch {
    return false;
  }
}

export function LoginPage() {
  const market = useMarket();
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [handoffDone, setHandoffDone] = useState(false);

  useEffect(() => {
    if (tryConsumeApexHandoff()) {
      setHandoffDone(true);
      navigate("/dashboard", { replace: true });
    }
  }, [navigate]);

  if (handoffDone || isAuthenticated()) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      const redirectTo = (location.state as { from?: string } | null)?.from ?? "/dashboard";
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to sign in");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm space-y-4 rounded-xl border border-slate-200 bg-white p-8 shadow-sm"
      >
        <h1 className="text-xl font-semibold text-slate-900">Sign in to {market.brand_name}</h1>
        <input
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          placeholder="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <input
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          placeholder="Password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        {error && <ErrorBanner message={error} />}
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </Button>
        <p className="text-center text-sm text-slate-500">
          Don't have an account?{" "}
          <Link to="/register" className="text-brand-600 underline">
            Register
          </Link>
        </p>
      </form>
    </div>
  );
}
