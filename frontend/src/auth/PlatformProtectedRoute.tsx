import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "./useAuth";

export function PlatformProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, currentUser } = useAuth();

  if (!isAuthenticated()) {
    return <Navigate to="/login" replace />;
  }
  if (!currentUser?.is_platform_admin) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}
