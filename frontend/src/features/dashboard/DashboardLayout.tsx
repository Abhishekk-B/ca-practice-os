import {
  Briefcase,
  Building2,
  CalendarClock,
  CheckSquare,
  FolderLock,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldAlert,
  Users,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { Button, StatusBadge } from "@/components/ui/Primitives";
import { NotificationBell } from "@/features/notifications/NotificationBell";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function DashboardLayout() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const mfaSetupRequired = useAuthStore((state) => state.mfaSetupRequired);
  const sidebarOpen = useAuthStore((state) => state.sidebarOpen);
  const toggleSidebar = useAuthStore((state) => state.toggleSidebar);
  const clearSession = useAuthStore((state) => state.clearSession);

  const handleLogout = async () => {
    try {
      await apiRequest("/auth/logout/", { method: "POST", skipAuthRefresh: true });
    } finally {
      clearSession();
      navigate("/login", { replace: true });
    }
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? "bg-brand-50 text-brand-700"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <div className="flex min-h-screen bg-slate-50">
      {sidebarOpen ? (
        <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
          <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
            <Building2 className="h-6 w-6 text-brand-600" />
            <div>
              <p className="text-sm font-semibold text-slate-900">CA PracticeOS</p>
              <p className="text-[11px] text-slate-500">Staff Workspace</p>
            </div>
          </div>
          <nav className="flex-1 space-y-1 p-3">
            <NavLink to="/dashboard" end className={navLinkClass}>
              <LayoutDashboard className="h-4 w-4" />
              Overview & Security
            </NavLink>
            <NavLink to="/dashboard/clients" className={navLinkClass}>
              <Users className="h-4 w-4" />
              Client CRM
            </NavLink>
            <NavLink to="/dashboard/services" className={navLinkClass}>
              <Briefcase className="h-4 w-4" />
              Services &amp; Onboarding
            </NavLink>
            <NavLink to="/dashboard/compliance" className={navLinkClass}>
              <CalendarClock className="h-4 w-4" />
              Compliance Calendar
            </NavLink>
            <NavLink to="/dashboard/tasks" className={navLinkClass}>
              <CheckSquare className="h-4 w-4" />
              Task Board
            </NavLink>
            <NavLink to="/dashboard/documents" className={navLinkClass}>
              <FolderLock className="h-4 w-4" />
              Document Vault
            </NavLink>
            <NavLink to="/dashboard/billing" className={navLinkClass}>
              <IndianRupee className="h-4 w-4" />
              Billing &amp; Receivables
            </NavLink>
          </nav>
          <div className="border-t border-slate-200 p-4 text-xs text-slate-500">
            <p className="truncate font-medium text-slate-800">{user?.full_name}</p>
            <p className="truncate">{user?.email}</p>
          </div>
        </aside>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3.5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleSidebar}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              aria-label="Toggle navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm font-semibold text-slate-900">Practice Management</span>
          </div>
          <div className="flex items-center gap-3">
            <NotificationBell />
            <StatusBadge label={user?.role ?? "STAFF"} tone="info" />
            <Button variant="secondary" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" />
              Logout
            </Button>
          </div>
        </header>

        <main className="flex-1 p-6">
          {mfaSetupRequired ? (
            <div className="mb-6 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              <ShieldAlert className="h-5 w-5 shrink-0" />
              <span>
                Action required: Enroll TOTP MFA on the Overview page to secure your CA staff
                account.
              </span>
            </div>
          ) : null}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
