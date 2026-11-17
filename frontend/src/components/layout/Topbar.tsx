import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import { Button } from "../ui/Button";

function EditionChip({ entitlements }: { entitlements: ReturnType<typeof useAuth>["entitlements"] }) {
  if (!entitlements) return null;

  const label = entitlements.edition === "enterprise" ? "Enterprise" : "Mini";
  let tone = "bg-slate-100 text-slate-600";
  let suffix = "";

  if (entitlements.status === "trialing") {
    tone = "bg-blue-50 text-blue-700";
    suffix = " · Trial";
  } else if (entitlements.grace || entitlements.status === "past_due") {
    tone = "bg-amber-50 text-amber-700";
    suffix = " · Past due";
  } else if (entitlements.edition === "enterprise") {
    tone = "bg-brand-50 text-brand-700";
  }

  return <span className={`rounded-full px-3 py-1 text-xs font-semibold ${tone}`}>{label}{suffix}</span>;
}

export function Topbar() {
  const { currentUser, org, entitlements, logout } = useAuth();
  const { pathname } = useLocation();
  const inPlatform = pathname.startsWith("/platform");
  const linkClass = "text-sm font-medium text-brand-600 hover:text-brand-700";

  return (
    <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
      {/* Platform admins who also have a workspace switch between it and the
          Platform console here (an admin without one is sent to /platform). */}
      <div>
        {currentUser?.is_platform_admin && !inPlatform && (
          <Link to="/platform" className={linkClass}>
            Platform console
          </Link>
        )}
        {inPlatform && org && (
          <Link to="/dashboard" className={linkClass}>
            ← Back to workspace
          </Link>
        )}
      </div>
      <div className="flex items-center gap-4">
        <EditionChip entitlements={entitlements} />
        <Link to="/account" className="text-sm text-slate-600 hover:text-slate-900" title="Account settings">
          {currentUser?.email}
        </Link>
        <Button variant="secondary" onClick={logout}>
          Sign out
        </Button>
      </div>
    </header>
  );
}
