import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

import { Button, Card, FormField } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import {
  type FeeInvoiceItem,
  PAYMENT_MODE_LABELS,
  type PaymentMode,
  type RecordPaymentPayload,
  type RecordPaymentResponse,
} from "@/types/billing";

interface RecordPaymentModalProps {
  invoice: FeeInvoiceItem | null;
  onClose: () => void;
}

export function RecordPaymentModal({ invoice, onClose }: RecordPaymentModalProps) {
  const queryClient = useQueryClient();

  const [amountReceived, setAmountReceived] = useState("0.00");
  const [tdsDeducted, setTdsDeducted] = useState("0.00");
  const [paymentMode, setPaymentMode] = useState<PaymentMode>("NEFT_RTGS");
  const [referenceNo, setReferenceNo] = useState("");
  const [notes, setNotes] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!invoice) return;
    setAmountReceived(invoice.balance_due);
    setTdsDeducted("0.00");
    setPaymentMode("NEFT_RTGS");
    setReferenceNo("");
    setNotes("");
    setErrorMessage(null);
  }, [invoice]);

  const mutation = useMutation({
    mutationFn: (payload: RecordPaymentPayload) =>
      apiRequest<RecordPaymentResponse>(`/billing/invoices/${invoice!.id}/record-payment/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["billing"] });
      onClose();
    },
    onError: (err) => {
      setErrorMessage(
        err instanceof ApiClientError ? err.envelope.message : "Failed to record payment."
      );
    },
  });

  if (!invoice) return null;

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate({
      amount_received: amountReceived || "0.00",
      tds_deducted: tdsDeducted || "0.00",
      payment_mode: paymentMode,
      reference_no: referenceNo,
      notes,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Record Payment and TDS"
    >
      <Card className="w-full max-w-md p-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Record Payment / TDS</h2>
            <p className="text-xs text-slate-500">
              {invoice.invoice_no} • {invoice.client_org_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:bg-slate-100"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
          <div>
            <span className="text-slate-500">Invoice Total:</span>{" "}
            <span className="font-mono font-semibold text-slate-900">₹ {invoice.total_amount}</span>
          </div>
          <div>
            <span className="text-slate-500">Balance Due:</span>{" "}
            <span className="font-mono font-semibold text-rose-700">₹ {invoice.balance_due}</span>
          </div>
        </div>

        {errorMessage ? (
          <div className="mt-3 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">{errorMessage}</div>
        ) : null}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <FormField label="Amount Received (₹)" htmlFor="pay-amt" required>
              <input
                id="pay-amt"
                type="number"
                step="0.01"
                min="0"
                required
                value={amountReceived}
                onChange={(e) => setAmountReceived(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </FormField>

            <FormField label="TDS Deducted (₹)" htmlFor="pay-tds">
              <input
                id="pay-tds"
                type="number"
                step="0.01"
                min="0"
                value={tdsDeducted}
                onChange={(e) => setTdsDeducted(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <FormField label="Payment Mode" htmlFor="pay-mode">
              <select
                id="pay-mode"
                value={paymentMode}
                onChange={(e) => setPaymentMode(e.target.value as PaymentMode)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {Object.entries(PAYMENT_MODE_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="UTR / Reference No." htmlFor="pay-ref">
              <input
                id="pay-ref"
                type="text"
                value={referenceNo}
                onChange={(e) => setReferenceNo(e.target.value)}
                placeholder="UTR123456"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </FormField>
          </div>

          <FormField label="Notes" htmlFor="pay-notes">
            <input
              id="pay-notes"
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Sec 194J TDS 10% deducted by client"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Recording..." : "Save Payment"}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
