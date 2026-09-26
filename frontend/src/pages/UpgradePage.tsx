import { Link } from "react-router-dom";
import { Button } from "../components/ui/Button";

export function UpgradePage() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="w-full max-w-md space-y-4 rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <h1 className="text-xl font-semibold text-slate-900">This is an Enterprise feature</h1>
        <p className="text-sm text-slate-600">
          This page is part of StockNova's Lab modules, available on the Enterprise plan. Your organization is
          currently on Mini.
        </p>
        <Link to="/dashboard">
          <Button className="w-full">Back to Dashboard</Button>
        </Link>
      </div>
    </div>
  );
}
