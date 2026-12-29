import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { IndianRupee, Plus, Receipt, Send } from "lucide-react";
import { useMemo, useState } from "react";

import {
  type BadgeTone,
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { CreateInvoiceDrawer } from "@/features/dashboard/billing/CreateInvoiceDrawer";
import { RecordPaymentModal } from "@/features/dashboard/billing/RecordPaymentModal";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import {
  type BillingType,
  type FeeInvoiceItem,
  INVOICE_STATUS_LABELS,
  type InvoiceStatus,
  type ReceivablesAgingSummary,
} from "@/types/billing";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

const INVOICE_TONES: Record<InvoiceStatus, BadgeTone> = {
  DRAFT: "neutral",
  SENT: "info",
  PARTIALLY_PAID: "warning",
  PAID: "success",
  OVERDUE: "danger",
  VOID: "neutral",
};

function sumTwoRupeeStrings(a: string, b: string): string {
  const paiseA = Math.round(Number.parseFloat(a || "0") * 100);
  const paiseB = Math.round(Number.parseFloat(b || "0") * 100);
  return ((paiseA + paiseB) / 100).toFixed(2);
}

export function BillingPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWriteBilling =
    user?.role === "MANAGING_PARTNER" ||
    user?.role === "PARTNER" ||
    user?.role === "BILLING_ADMIN";

  const [clientFilter, setClientFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState<InvoiceStatus | "ALL">("ALL");
  const [typeFilter, setTypeFilter] = useState<BillingType | "ALL">("ALL");
  const [createOpen, setCreateOpen] = useState(false);
  const [paymentTarget, setPaymentTarget] = useState<FeeInvoiceItem | null>(null);

  const clientsQuery = useQuery({
    queryKey: ["clients", "for-billing"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=100"),
  });

  const agingQuery = useQuery({
    queryKey: ["billing", "aging-summary"],
    queryFn: () => apiRequest<ReceivablesAgingSummary>("/billing/aging-summary/"),
  });

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page_size", "100");
    if (clientFilter !== "ALL") params.set("client_org", clientFilter);
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (typeFilter !== "ALL") params.set("billing_type", typeFilter);
    return `?${params.toString()}`;
  }, [clientFilter, statusFilter, typeFilter]);

  const invoicesQuery = useQuery({
    queryKey: ["billing", "invoices", clientFilter, statusFilter, typeFilter],
    queryFn: () => apiRequest<PaginatedResponse<FeeInvoiceItem>>(`/billing/invoices/${queryString}`),
  });

  const sendMutation = useMutation({
    mutationFn: (invoiceId: string) =>
      apiRequest<FeeInvoiceItem>(`/billing/invoices/${invoiceId}/send/`, {
        method: "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["billing"] });
    },
  });

  const aging = agingQuery.data;
  const overdue60Plus = aging
    ? sumTwoRupeeStrings(aging.days_61_90, aging.days_90_plus)
    : "0.00";
  const invoices = invoicesQuery.data?.results ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Fee &amp; Payment Tracking</h1>
          <p className="text-sm text-slate-600">
            Receivables aging, retainer/milestone invoicing, and TDS-aware payment reconciliation.
          </p>
        </div>

        {canWriteBilling ? (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            Create Invoice
          </Button>
        ) : null}
      </div>

      {/* Receivables Aging KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Current (Not Due)", value: aging?.current ?? "0.00", accent: "text-slate-900" },
          { label: "1–30 Days Overdue", value: aging?.days_1_30 ?? "0.00", accent: "text-amber-700" },
          { label: "31–60 Days Overdue", value: aging?.days_31_60 ?? "0.00", accent: "text-orange-700" },
          { label: "60+ Days Overdue", value: overdue60Plus, accent: "text-rose-700" },
        ].map((kpi) => (
          <Card key={kpi.label} className="p-5">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              {kpi.label}
            </p>
            {agingQuery.isLoading ? (
              <LoadingSkeleton className="mt-2 h-7 w-28" />
            ) : (
              <p className={`mt-1.5 font-mono text-2xl font-bold ${kpi.accent}`}>₹ {kpi.value}</p>
            )}
          </Card>
        ))}
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-3">
          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter invoices by client"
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
            onChange={(e) => setStatusFilter(e.target.value as InvoiceStatus | "ALL")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter invoices by status"
          >
            <option value="ALL">All Statuses</option>
            {Object.entries(INVOICE_STATUS_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as BillingType | "ALL")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter invoices by billing type"
          >
            <option value="ALL">All Billing Types</option>
            <option value="RETAINER">Retainer</option>
            <option value="MILESTONE">Milestone</option>
          </select>
        </div>
      </Card>

      {/* FeeInvoice Table */}
      {invoicesQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-12 w-full" />
          <LoadingSkeleton className="h-12 w-full" />
        </Card>
      ) : invoices.length === 0 ? (
        <EmptyState
          icon={<Receipt className="h-10 w-10" />}
          title="No fee invoices found"
          description="Create a retainer or milestone invoice to track receivables and TDS deductions."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Invoice</th>
                  <th className="px-4 py-3">Client</th>
                  <th className="px-4 py-3">Due Date</th>
                  <th className="px-4 py-3 text-right">Total</th>
                  <th className="px-4 py-3 text-right">Balance Due</th>
                  <th className="px-4 py-3">Status</th>
                  {canWriteBilling ? <th className="px-4 py-3 text-right">Actions</th> : null}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-semibold text-slate-900">
                        {inv.invoice_no}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {inv.billing_type} • FY {inv.fy}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">{inv.client_org_name}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{inv.due_date}</td>
                    <td className="px-4 py-3 text-right font-mono text-xs text-slate-900">
                      ₹ {inv.total_amount}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-slate-900">
                      ₹ {inv.balance_due}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        label={INVOICE_STATUS_LABELS[inv.status]}
                        tone={INVOICE_TONES[inv.status]}
                      />
                    </td>
                    {canWriteBilling ? (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          {inv.status === "DRAFT" ? (
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={sendMutation.isPending}
                              onClick={() => sendMutation.mutate(inv.id)}
                            >
                              <Send className="h-3.5 w-3.5" />
                              Send
                            </Button>
                          ) : null}
                          {inv.status !== "PAID" && inv.status !== "VOID" ? (
                            <Button size="sm" onClick={() => setPaymentTarget(inv)}>
                              <IndianRupee className="h-3.5 w-3.5" />
                              Record Payment / TDS
                            </Button>
                          ) : null}
                        </div>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <CreateInvoiceDrawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        clients={clientsQuery.data?.results ?? []}
      />

      <RecordPaymentModal invoice={paymentTarget} onClose={() => setPaymentTarget(null)} />
    </div>
  );
}
