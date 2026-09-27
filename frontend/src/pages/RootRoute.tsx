import { Navigate } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { LandingPage } from "./LandingPage";

// The "/" path is shared: logged-out visitors see marketing, logged-in
// visitors go straight to their workspace.
export function RootRoute() {
  const { isAuthenticated } = useAuth();
  return isAuthenticated() ? <Navigate to="/dashboard" replace /> : <LandingPage />;
}
