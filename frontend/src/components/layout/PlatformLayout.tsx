import { Outlet } from "react-router-dom";
import { Topbar } from "./Topbar";

export function PlatformLayout() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Topbar />
      <main className="p-6">
        <Outlet />
      </main>
    </div>
  );
}
