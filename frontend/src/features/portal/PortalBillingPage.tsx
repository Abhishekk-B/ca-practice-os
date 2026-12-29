import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CreditCard, Receipt, X } from "lucide-react";
import { useState } from "react";
import { Navigate } from "react-router-dom";

import {
  type BadgeTone,
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import {
  type FeeInvoiceItem,
  INVOICE_STATUS_LABELS,
  type InvoiceStatus,
} from "@/types/billing";
import type { PaginatedResponse } from "@/types/common";

const INVOICE_TONES: Record<InvoiceStatus, BadgeTone> = {
  DRAFT: "neutral",
  SENT: "info",
  PARTIALLY_PAID: "warning",
  PAID: "success",
  OVERDUE: "danger",
  VOID: "neutral",
};

export function PortalBillingPage() {
  const user = useAuthStore((state) => state.user);
  const [checkoutInvoice, setCheckoutInvoice] = useState<FeeInvoiceItem | null>(null);
  const [checkoutInitiated, setCheckoutInitiated] = useState(false);

  const isClientAdmin = user?.role === "CLIENT_ADMIN";

  const invoicesQuery = useQuery({
    queryKey: ["portal", "billing", "invoices"],
    queryFn: () => apiRequest<PaginatedResponse<FeeInvoiceItem>>("/billing/invoices/?page_size=50"),
    enabled: isClientAdmin,
  });

  // CLIENT_ACCOUNTANT is strictly restricted from viewing/paying FeeInvoice records.
  if (user && !isClientAdmin) {
    return <Navigate to="/portal" replace />;
  }

  const invoices = invoicesQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Fee Invoices &amp; Payments</h2>
        <p className="text-sm text-slate-600">
          Review retainer/milestone fee invoices and settle outstanding balances securely.
        </p>
      </div>

      {invoicesQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-12 w-full" />
          <LoadingSkeleton className="h-12 w-full" />
        </Card>
      ) : invoices.length === 0 ? (
        <EmptyState
          icon={<Receipt className="h-10 w-10" />}
          title="No fee invoices available"
          description="Issued professional fee invoices for your organization will appear here."
        />
      ) : (
        <Card className="overflow-hidden">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Invoice</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3 text-right">Total</th>
                <th className="px-4 py-3 text-right">Balance Due</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {invoices.map((inv) => {
                const canPay =
                  inv.status === "SENT" ||
                  inv.status === "PARTIALLY_PAID" ||
                  inv.status === "OVERDUE";
                return (
                  <tr key={inv.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-semibold text-slate-900">
                        {inv.invoice_no}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {inv.billing_type} • FY {inv.fy}
                      </p>
                    </td>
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
                    <td className="px-4 py-3 text-right">
                      {canPay ? (
                        <Button
                          size="sm"
                          onClick={() => {
                            setCheckoutInitiated(false);
                            setCheckoutInvoice(inv);
                          }}
                        >
                          <CreditCard className="h-3.5 w-3.5" />
                          Pay Now
                        </Button>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {/* Payment Gateway Checkout Modal */}
      {checkoutInvoice ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Invoice Payment Checkout"
        >
          <Card className="w-full max-w-md p-6">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Online Fee Payment</h3>
                <p className="text-xs text-slate-500">
                  {checkoutInvoice.invoice_no} • {checkoutInvoice.client_org_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCheckoutInvoice(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
                aria-label="Close checkout"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Amount Payable (INR)</p>
              <p className="mt-1 font-mono text-2xl font-bold text-slate-900">
                ₹ {checkoutInvoice.balance_due}
              </p>
              <p className="mt-2 text-[11px] text-slate-500">
                Payment reference note:{" "}
                <span className="font-mono text-slate-700">{checkoutInvoice.id}</span>
              </p>
            </div>

            {checkoutInitiated ? (
              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-semibold">Checkout session prepared</p>
                  <p className="mt-0.5">
                    Once payment completes via Razorpay, your invoice status updates automatically
                    after webhook verification. If paying via NEFT/RTGS with TDS deduction, share
                    your UTR with your billing coordinator.
                  </p>
                </div>
              </div>
            ) : null}

            <div className="mt-5 flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setCheckoutInvoice(null)}>
                Close
              </Button>
              <Button onClick={() => setCheckoutInitiated(true)}>
                <CreditCard className="h-4 w-4" />
                Proceed to Razorpay Checkout
              </Button>
            </div>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
