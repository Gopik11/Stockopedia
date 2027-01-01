import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import { Button } from "../ui/Button";

function EditionChip({ entitlements }: { entitlements: ReturnType<typeof useAuth>["entitlements"] }) {
  if (!entitlements) return null;
  const label = entitlements.edition === "enterprise" ? "Enterprise" : "Mini";
  let tone = "border-slate-200 bg-slate-50 text-slate-600";
  let suffix = "";
  if (entitlements.status === "trialing") { tone = "border-blue-200 bg-blue-50 text-blue-700"; suffix = " · Trial"; }
  else if (entitlements.grace || entitlements.status === "past_due") { tone = "border-amber-200 bg-amber-50 text-amber-700"; suffix = " · Past due"; }
  else if (entitlements.edition === "enterprise") tone = "border-indigo-200 bg-indigo-50 text-indigo-700";
  return <span className={`rounded-full border px-3 py-1 text-[10px] font-bold tracking-wide ${tone}`}>{label}{suffix}</span>;
}

export function Topbar() {
  const { currentUser, org, entitlements, logout } = useAuth();
  const { pathname } = useLocation();
  const inPlatform = pathname.startsWith("/platform");
  const linkClass = "text-xs font-semibold text-indigo-600 transition hover:text-cyan-700";
  return (
    <header className="sticky top-0 z-30 flex min-h-[68px] items-center justify-between border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <div className="md:hidden grid h-8 w-8 place-items-center rounded-lg bg-[#14213d] text-xs font-black text-cyan-300">N</div>
        {currentUser?.is_platform_admin && !inPlatform && <Link to="/platform" className={linkClass}>Platform console</Link>}
        {inPlatform && org && <Link to="/dashboard" className={linkClass}>← Back to workspace</Link>}
        {!inPlatform && <span className="hidden text-[10px] font-semibold uppercase tracking-[.16em] text-slate-400 sm:inline">Intelligence before investment</span>}
      </div>
      <div className="flex items-center gap-2 sm:gap-4">
        <EditionChip entitlements={entitlements} />
        <Link to="/account" className="max-w-[150px] truncate text-xs font-medium text-slate-500 transition hover:text-slate-900 sm:max-w-none" title="Account settings">{currentUser?.email}</Link>
        <Button variant="secondary" onClick={logout}>Sign out</Button>
      </div>
    </header>
  );
}
