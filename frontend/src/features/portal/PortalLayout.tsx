import { Building2, LogOut } from "lucide-react";
import { Outlet, useNavigate } from "react-router-dom";

import { Button, StatusBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function PortalLayout() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const clearSession = useAuthStore((state) => state.clearSession);

  const handleLogout = async () => {
    try {
      await apiRequest("/auth/logout/", { method: "POST", skipAuthRefresh: true });
    } finally {
      clearSession();
      navigate("/login", { replace: true });
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Building2 className="h-6 w-6 text-brand-600" />
            <div>
              <h1 className="text-base font-semibold text-slate-900">CA PracticeOS — Client Portal</h1>
              <p className="text-xs text-slate-500">{user?.email}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <StatusBadge label={user?.role ?? "CLIENT"} tone="success" />
            <Button variant="secondary" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" />
              Logout
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}
