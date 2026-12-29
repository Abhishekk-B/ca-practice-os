import { useQuery } from "@tanstack/react-query";
import {
  Briefcase,
  CalendarClock,
  FileWarning,
  IndianRupee,
  Upload,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Card, LoadingSkeleton, StatusBadge } from "@/components/ui/Primitives";
import { MFASetupCard } from "@/features/auth/MFASetupCard";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { PortalDashboardSummary } from "@/types/portal";

export function PortalHomePage() {
  const user = useAuthStore((state) => state.user);

  const dashboardQuery = useQuery({
    queryKey: ["portal", "dashboard"],
    queryFn: () => apiRequest<PortalDashboardSummary>("/portal/dashboard/"),
  });

  const data = dashboardQuery.data;

  return (
    <div className="space-y-6">
      {/* KPI Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase text-slate-500">Active Services</span>
            <Briefcase className="h-4 w-4 text-brand-600" />
          </div>
          {dashboardQuery.isLoading ? (
            <LoadingSkeleton className="mt-2 h-8 w-12" />
          ) : (
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {data?.active_services_count ?? 0}
            </p>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase text-slate-500">
              Pending Document Requests
            </span>
            <FileWarning className="h-4 w-4 text-amber-600" />
          </div>
          {dashboardQuery.isLoading ? (
            <LoadingSkeleton className="mt-2 h-8 w-12" />
          ) : (
            <p className="mt-1 text-2xl font-bold text-amber-700">
              {data?.pending_document_requests_count ?? 0}
            </p>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase text-slate-500">
              Upcoming Milestones
            </span>
            <CalendarClock className="h-4 w-4 text-brand-600" />
          </div>
          {dashboardQuery.isLoading ? (
            <LoadingSkeleton className="mt-2 h-8 w-12" />
          ) : (
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {data?.upcoming_compliance_count ?? 0}
            </p>
          )}
        </Card>

        {user?.role === "CLIENT_ADMIN" ? (
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase text-slate-500">Unpaid Fees</span>
              <IndianRupee className="h-4 w-4 text-rose-600" />
            </div>
            {dashboardQuery.isLoading ? (
              <LoadingSkeleton className="mt-2 h-8 w-24" />
            ) : (
              <p className="mt-1 font-mono text-2xl font-bold text-slate-900">
                ₹ {data?.unpaid_total ?? "0.00"}
              </p>
            )}
            <Link
              to="/portal/billing"
              className="mt-2 inline-block text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              View Invoices ({data?.unpaid_invoices_count ?? 0}) →
            </Link>
          </Card>
        ) : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Pending Document Requests */}
        <Card className="p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Pending Document Requests</h2>
            <Link
              to="/portal/documents"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              <Upload className="h-3.5 w-3.5" />
              Upload Documents
            </Link>
          </div>

          {dashboardQuery.isLoading ? (
            <div className="mt-4 space-y-2">
              <LoadingSkeleton className="h-10 w-full" />
              <LoadingSkeleton className="h-10 w-full" />
            </div>
          ) : !data || data.pending_document_requests.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No pending document requests.</p>
          ) : (
            <div className="mt-4 divide-y divide-slate-200">
              {data.pending_document_requests.map((task) => (
                <div key={task.id} className="flex items-center justify-between py-3 text-xs">
                  <div>
                    <p className="font-medium text-slate-900">{task.title}</p>
                    <p className="text-slate-500">
                      {task.client_org_name} • Due: {task.due_date ?? "Flexible"}
                    </p>
                  </div>
                  <StatusBadge label="Documents Pending" tone="warning" />
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Upcoming Compliance Milestones */}
        <Card className="p-6">
          <h2 className="text-base font-semibold text-slate-900">Upcoming Compliance Milestones</h2>
          {dashboardQuery.isLoading ? (
            <div className="mt-4 space-y-2">
              <LoadingSkeleton className="h-10 w-full" />
              <LoadingSkeleton className="h-10 w-full" />
            </div>
          ) : !data || data.upcoming_compliance.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No upcoming compliance deadlines.</p>
          ) : (
            <div className="mt-4 divide-y divide-slate-200">
              {data.upcoming_compliance.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between py-3 text-xs">
                  <div>
                    <p className="font-medium text-slate-900">{ev.template_name}</p>
                    <p className="text-slate-500">
                      FY {ev.fy} • {ev.period_key}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold text-slate-900">{ev.effective_due_date}</p>
                    <StatusBadge label={ev.status} tone="info" />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Active Services */}
      <Card className="p-6">
        <h2 className="text-base font-semibold text-slate-900">Active Practice Services</h2>
        {dashboardQuery.isLoading ? (
          <LoadingSkeleton className="mt-3 h-10 w-full" />
        ) : !data || data.active_services.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No active service subscriptions found.</p>
        ) : (
          <div className="mt-3 flex flex-wrap gap-2">
            {data.active_services.map((sub) => (
              <StatusBadge
                key={sub.id}
                label={`${sub.service_name} (${sub.client_org_name})`}
                tone="success"
              />
            ))}
          </div>
        )}
      </Card>

      <MFASetupCard />
    </div>
  );
}
