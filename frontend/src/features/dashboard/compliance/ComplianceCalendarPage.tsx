import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CalendarClock, List, X } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";

import {
  type BadgeTone,
  Button,
  Card,
  EmptyState,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  COMPLIANCE_STATUS_LABELS,
  type ComplianceEvent,
  type ComplianceEventStatus,
  type OverrideComplianceDatePayload,
} from "@/types/compliance";

const COMPLIANCE_TONES: Record<ComplianceEventStatus, BadgeTone> = {
  UPCOMING: "info",
  IN_PROGRESS: "warning",
  COMPLETED: "success",
  OVERDUE: "danger",
  WAIVED: "neutral",
};

export function ComplianceCalendarPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const isPartner = user?.role === "MANAGING_PARTNER" || user?.role === "PARTNER";

  const [viewMode, setViewMode] = useState<"list" | "monthly">("list");
  const [fyFilter, setFyFilter] = useState<string>("ALL");
  const [clientFilter, setClientFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<ComplianceEventStatus | "ALL">("ALL");

  const [overrideTarget, setOverrideTarget] = useState<ComplianceEvent | null>(null);
  const [overrideDate, setOverrideDate] = useState("");
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideError, setOverrideError] = useState<string | null>(null);

  const clientsQuery = useQuery({
    queryKey: ["clients", "for-compliance-filter"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=100"),
  });

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page_size", "100");
    if (fyFilter !== "ALL") params.set("fy", fyFilter);
    if (clientFilter !== "ALL") params.set("client_org", clientFilter);
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    return `?${params.toString()}`;
  }, [clientFilter, fyFilter, statusFilter]);

  const eventsQuery = useQuery({
    queryKey: ["compliance", "events", fyFilter, clientFilter, statusFilter],
    queryFn: () =>
      apiRequest<PaginatedResponse<ComplianceEvent>>(`/compliance/events/${queryString}`),
  });

  const overrideMutation = useMutation({
    mutationFn: ({
      eventId,
      payload,
    }: {
      eventId: string;
      payload: OverrideComplianceDatePayload;
    }) =>
      apiRequest<ComplianceEvent>(`/compliance/events/${eventId}/override-date/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setOverrideError(null);
      setOverrideTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["compliance", "events"] });
    },
    onError: (err) => {
      setOverrideError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to override deadline."
      );
    },
  });

  const events = eventsQuery.data?.results ?? [];

  const groupedByMonth = useMemo(() => {
    const map = new Map<string, ComplianceEvent[]>();
    for (const ev of events) {
      const monthKey = ev.effective_due_date.slice(0, 7);
      const list = map.get(monthKey) ?? [];
      list.push(ev);
      map.set(monthKey, list);
    }
    return Array.from(map.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  }, [events]);

  const openOverrideModal = (ev: ComplianceEvent) => {
    setOverrideTarget(ev);
    setOverrideDate(ev.override_date ?? ev.due_date);
    setOverrideReason(ev.override_reason);
    setOverrideError(null);
  };

  const handleOverrideSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!overrideTarget) return;
    overrideMutation.mutate({
      eventId: overrideTarget.id,
      payload: {
        override_date: overrideDate,
        override_reason: overrideReason,
      },
    });
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Compliance Calendar</h1>
          <p className="text-sm text-slate-600">
            Rule-driven statutory deadlines with Partner-audited date overrides.
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          <button
            type="button"
            onClick={() => setViewMode("list")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
              viewMode === "list" ? "bg-brand-600 text-white" : "text-slate-600"
            }`}
          >
            <List className="h-3.5 w-3.5" />
            List View
          </button>
          <button
            type="button"
            onClick={() => setViewMode("monthly")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
              viewMode === "monthly" ? "bg-brand-600 text-white" : "text-slate-600"
            }`}
          >
            <Calendar className="h-3.5 w-3.5" />
            Monthly View
          </button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-3">
          <select
            value={fyFilter}
            onChange={(e) => setFyFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter by financial year"
          >
            <option value="ALL">All Financial Years</option>
            <option value="2026-27">FY 2026-27</option>
            <option value="2025-26">FY 2025-26</option>
            <option value="2024-25">FY 2024-25</option>
          </select>

          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter by client"
          >
            <option value="ALL">All Clients</option>
            {(clientsQuery.data?.results ?? []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as ComplianceEventStatus | "ALL")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter by status"
          >
            <option value="ALL">All Statuses</option>
            {Object.entries(COMPLIANCE_STATUS_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </Card>

      {eventsQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-10 w-full" />
          <LoadingSkeleton className="h-10 w-full" />
        </Card>
      ) : events.length === 0 ? (
        <EmptyState
          icon={<CalendarClock className="h-10 w-10" />}
          title="No compliance events found"
          description="Subscribe clients to services with active ComplianceTemplates to generate upcoming events."
        />
      ) : viewMode === "list" ? (
        <Card className="overflow-hidden">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Compliance Item</th>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">FY / Period</th>
                <th className="px-4 py-3">Effective Due Date</th>
                <th className="px-4 py-3">Status</th>
                {isPartner ? <th className="px-4 py-3 text-right">Partner Action</th> : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {events.map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{ev.template_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{ev.client_org_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    FY {ev.fy} • {ev.period_key}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <span className="font-medium text-slate-900">{ev.effective_due_date}</span>
                    {ev.override_date ? (
                      <span className="ml-2 text-[11px] text-amber-700">
                        (Overridden from {ev.due_date})
                      </span>
                    ) : null}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={COMPLIANCE_STATUS_LABELS[ev.status]}
                      tone={COMPLIANCE_TONES[ev.status]}
                    />
                  </td>
                  {isPartner ? (
                    <td className="px-4 py-3 text-right">
                      <Button variant="secondary" size="sm" onClick={() => openOverrideModal(ev)}>
                        Override Deadline
                      </Button>
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {groupedByMonth.map(([monthKey, monthEvents]) => (
            <Card key={monthKey} className="p-5">
              <h2 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                {monthKey} ({monthEvents.length})
              </h2>
              <div className="mt-3 space-y-2.5">
                {monthEvents.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-medium text-slate-900">{ev.template_name}</p>
                      <p className="text-slate-500">
                        {ev.client_org_name} • Due {ev.effective_due_date}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        label={COMPLIANCE_STATUS_LABELS[ev.status]}
                        tone={COMPLIANCE_TONES[ev.status]}
                      />
                      {isPartner ? (
                        <Button variant="ghost" size="sm" onClick={() => openOverrideModal(ev)}>
                          Override
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Partner-Only Override Deadline Modal */}
      {overrideTarget ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Override Compliance Deadline"
        >
          <Card className="w-full max-w-md p-6">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Override Deadline</h2>
                <p className="text-xs text-slate-500">
                  {overrideTarget.template_name} • {overrideTarget.client_org_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setOverrideTarget(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {overrideError ? (
              <div className="mt-3 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">
                {overrideError}
              </div>
            ) : null}

            <form onSubmit={handleOverrideSubmit} className="mt-4 space-y-4">
              <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                Original template due date:{" "}
                <span className="font-semibold text-slate-900">{overrideTarget.due_date}</span>
              </div>

              <FormField label="Override Due Date" htmlFor="ovr-date" required>
                <input
                  id="ovr-date"
                  type="date"
                  required
                  value={overrideDate}
                  onChange={(e) => setOverrideDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </FormField>

              <FormField label="Override Reason (Audit Logged)" htmlFor="ovr-reason" required>
                <textarea
                  id="ovr-reason"
                  rows={3}
                  required
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="CBIC notification extension / Partner approved deferral"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </FormField>

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="secondary" onClick={() => setOverrideTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={overrideMutation.isPending}>
                  {overrideMutation.isPending ? "Saving..." : "Confirm Override"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
