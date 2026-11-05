import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import { visibleNav, type NavItem } from "../../config/nav";
import { useMarket } from "../../market/MarketProvider";

function NavLinks({ items }: { items: NavItem[] }) {
  return (
    <>
      {items.map((link) => (
        <NavLink
          key={link.to}
          to={link.to}
          className={({ isActive }) =>
            `rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
            }`
          }
        >
          {link.label}
        </NavLink>
      ))}
    </>
  );
}

export function Sidebar() {
  const { entitlements } = useAuth();
  const market = useMarket();
  const { mini, lab } = visibleNav(entitlements, market);
  const [labOpen, setLabOpen] = useState(false);

  return (
    <aside className="w-60 shrink-0 border-r border-slate-200 bg-white">
      <div className="px-5 py-6">
        <span className="text-lg font-bold text-brand-700">{market.brand_name}</span>
      </div>
      <nav className="flex flex-col gap-1 px-3">
        <NavLinks items={mini} />

        {lab.length > 0 && (
          <div className="mt-3 border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={() => setLabOpen((open) => !open)}
              className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-400 hover:text-slate-600"
            >
              <span>Lab</span>
              <span>{labOpen ? "−" : "+"}</span>
            </button>
            {labOpen && (
              <div className="flex flex-col gap-1">
                <NavLinks items={lab} />
              </div>
            )}
          </div>
        )}
      </nav>
    </aside>
  );
}
