import { useAuth } from "../../auth/useAuth";
import { Button } from "../ui/Button";

export function Topbar() {
  const { currentUser, logout } = useAuth();

  return (
    <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
      <div />
      <div className="flex items-center gap-4">
        <span className="text-sm text-slate-600">{currentUser?.email}</span>
        <Button variant="secondary" onClick={logout}>
          Sign out
        </Button>
      </div>
    </header>
  );
}
