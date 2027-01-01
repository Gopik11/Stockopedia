import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import { visibleNav, type NavItem } from "../../config/nav";
import { useMarket } from "../../market/MarketProvider";

function NavLinks({ items }: { items: NavItem[] }) {
  return <>{items.map((link) => (
    <NavLink key={link.to} to={link.to} className={({ isActive }) =>
      `group relative flex items-center rounded-xl px-3 py-2.5 text-[13px] font-medium transition-all duration-200 ${
        isActive
          ? "bg-white/[0.12] text-white shadow-[inset_0_0_0_1px_rgba(148,190,255,.12)] before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-full before:bg-cyan-300"
          : "text-slate-400 hover:bg-white/[0.06] hover:text-slate-100"
      }`
    }>{link.label}</NavLink>
  ))}</>;
}

export function Sidebar() {
  const { entitlements } = useAuth();
  const market = useMarket();
  const { mini, lab } = visibleNav(entitlements, market);
  const [labOpen, setLabOpen] = useState(false);

  return (
    <aside className="sticky top-0 hidden h-screen w-[248px] shrink-0 flex-col overflow-y-auto border-r border-slate-800/80 bg-[#101a33] text-white md:flex">
      <div className="border-b border-white/[0.07] px-5 py-6">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-cyan-300 to-blue-500 text-sm font-black text-[#10203b] shadow-lg shadow-cyan-950/30">N</div>
          <div className="min-w-0">
            <div className="truncate text-[15px] font-bold tracking-wide text-white">{market.brand_name}</div>
            <div className="mt-0.5 text-[9px] font-semibold uppercase tracking-[.2em] text-slate-500">Intelligence platform</div>
          </div>
        </div>
      </div>
      <nav aria-label="Main navigation" className="flex flex-1 flex-col gap-1 px-3 py-5">
        <div className="mb-2 px-3 text-[9px] font-bold uppercase tracking-[.2em] text-slate-600">Workspace</div>
        <NavLinks items={mini} />
        {lab.length > 0 && <div className="mt-5 border-t border-white/[0.07] pt-4">
          <button type="button" onClick={() => setLabOpen((open) => !open)} aria-expanded={labOpen}
            className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-[10px] font-bold uppercase tracking-[.18em] text-slate-500 transition hover:bg-white/[0.05] hover:text-slate-200">
            <span>Research lab</span><span className="text-sm">{labOpen ? "−" : "+"}</span>
          </button>
          {labOpen && <div className="mt-1 flex flex-col gap-1"><NavLinks items={lab} /></div>}
        </div>}
      </nav>
      <div className="m-3 rounded-xl border border-white/[0.08] bg-gradient-to-br from-white/[0.07] to-white/[0.02] p-3">
        <div className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" /><span className="text-[10px] font-semibold text-slate-300">Research workspace</span></div>
        <p className="mt-1.5 text-[10px] leading-relaxed text-slate-500">Evidence-led market intelligence</p>
      </div>
    </aside>
  );
}
