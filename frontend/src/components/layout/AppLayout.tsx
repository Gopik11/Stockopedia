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

  if (!org && currentUser?.is_platform_admin) {
    return <Navigate to="/platform" replace />;
  }

  if (entitlements && !entitlements.access) {
    return <BillingLockedPage />;
  }

  if (isMarketBlockedRoute(location.pathname, market)) {
    return <Navigate to="/dashboard" replace />;
  }

  if (!guardRoute(location.pathname, entitlements)) {
    return <Navigate to="/upgrade" replace />;
  }

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar />
      <div className="flex flex-1 flex-col">
        <Topbar />
        <main className="flex-1 p-6">
          {market.simulated_data && (
            <div className="mb-4 rounded-lg border border-amber-300 bg-amber-100 px-4 py-3 text-sm font-semibold text-amber-900" role="status" aria-label="Simulated market data">
              SIMULATED DATA — fictional development dataset; not actual market information.
            </div>
          )}
          {isLabRoute(location.pathname) && <LabBanner />}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
