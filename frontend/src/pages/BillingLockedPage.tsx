import { useAuth } from "../auth/useAuth";
import { Button } from "../components/ui/Button";

export function BillingLockedPage() {
  const { entitlements, org, logout } = useAuth();

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <div className="w-full max-w-md space-y-4 rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <h1 className="text-xl font-semibold text-slate-900">Subscription inactive</h1>
        <p className="text-sm text-slate-600">
          {org?.name ?? "This organization"}'s subscription
          {entitlements?.status ? ` (${entitlements.status})` : ""} no longer grants access to StockNova. Contact
          your organization's owner to resolve billing.
        </p>
        <Button variant="secondary" className="w-full" onClick={logout}>
          Sign out
        </Button>
      </div>
    </div>
  );
}
