import { ArrowRight, Building2 } from "lucide-react";
import { Link, Outlet } from "react-router-dom";

import { useAuthStore } from "@/stores/authStore";

export function PublicLayout() {
  const user = useAuthStore((state) => state.user);

  const portalTarget = user
    ? user.is_ca_staff
      ? "/dashboard"
      : "/portal"
    : "/login";

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link to="/" className="flex items-center gap-2.5">
            <Building2 className="h-6 w-6 text-brand-600" />
            <span className="text-lg font-semibold text-slate-900">CA PracticeOS</span>
          </Link>
          <nav className="flex items-center gap-6">
            <a href="#practice-areas" className="text-sm font-medium text-slate-600 hover:text-slate-900">
              Practice Areas
            </a>
            <a href="#consultation" className="text-sm font-medium text-slate-600 hover:text-slate-900">
              Consultation
            </a>
            <Link
              to={portalTarget}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              {user ? (user.is_ca_staff ? "Open Dashboard" : "Client Portal") : "Sign In"}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  );
}
