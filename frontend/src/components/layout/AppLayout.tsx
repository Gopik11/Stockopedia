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
          {isLabRoute(location.pathname) && <LabBanner />}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
