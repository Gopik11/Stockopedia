import { Link, Outlet } from "react-router-dom";
import { useMarket } from "../../market/MarketProvider";

export function PublicLayout() {
  const { brand_name: brand } = useMarket();
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <header className="border-b border-slate-200">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link to="/" className="text-lg font-bold text-brand-700">
            {brand}
          </Link>
          <nav className="flex items-center gap-6 text-sm font-medium text-slate-600">
            <Link to="/pricing" className="hover:text-slate-900">
              Pricing
            </Link>
            <Link to="/login" className="hover:text-slate-900">
              Sign in
            </Link>
            <Link
              to="/register"
              className="rounded-lg bg-brand-600 px-4 py-2 text-white transition-colors hover:bg-brand-700"
            >
              Start free trial
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 py-8 text-sm text-slate-500 sm:flex-row">
          <p>&copy; {new Date().getFullYear()} {brand}. Not investment advice.</p>
          <nav className="flex gap-6">
            <Link to="/pricing" className="hover:text-slate-700">
              Pricing
            </Link>
            <Link to="/legal/terms" className="hover:text-slate-700">
              Terms
            </Link>
            <Link to="/legal/privacy" className="hover:text-slate-700">
              Privacy
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
