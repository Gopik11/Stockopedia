import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/useAuth";
import { guardRoute, isLabRoute, isMarketBlockedRoute } from "../../config/nav";
import { useMarket } from "../../market/MarketProvider";
import { BillingLockedPage } from "../../pages/BillingLockedPage";
import { LabBanner } from "./LabBanner";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

export function AppLayout() {
  const { currentUser, org, entitlements } = useAuth();
  const location = useLocation();
  const market = useMarket();

  if (!org && currentUser?.is_platform_admin) return <Navigate to="/platform" replace />;
  if (entitlements && !entitlements.access) return <BillingLockedPage />;
  if (isMarketBlockedRoute(location.pathname, market)) return <Navigate to="/dashboard" replace />;
  if (!guardRoute(location.pathname, entitlements)) return <Navigate to="/upgrade" replace />;

  return (
    <div className="flex min-h-screen bg-transparent">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <main className="mx-auto w-full max-w-[1800px] flex-1 px-4 py-5 sm:px-6 lg:px-8 lg:py-7">
          {market.simulated_data && (
            <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300/70 bg-amber-50/90 px-4 py-3 text-sm font-semibold text-amber-950 shadow-sm" role="status" aria-label="Simulated market data">
              <span aria-hidden="true" className="mt-0.5 inline-block h-2 w-2 shrink-0 rounded-full bg-amber-500 ring-4 ring-amber-100" />
              <span><span className="font-extrabold tracking-wide">SIMULATED DATA</span><span className="ml-2 font-medium text-amber-800">Fictional development dataset; not actual market information.</span></span>
            </div>
          )}
          {isLabRoute(location.pathname) && <LabBanner />}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
