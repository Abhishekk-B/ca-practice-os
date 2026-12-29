import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button, Drawer, FormField } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type {
  BillingType,
  CreateFeeInvoicePayload,
  FeeInvoiceItem,
  InvoiceLineItem,
} from "@/types/billing";
import type { ClientOrganization } from "@/types/clients";

interface CreateInvoiceDrawerProps {
  open: boolean;
  onClose: () => void;
  clients: ClientOrganization[];
}

function sumLineItemsRupees(items: InvoiceLineItem[]): string {
  const totalPaise = items.reduce((acc, item) => {
    const parsed = Number.parseFloat(item.amount || "0");
    if (Number.isNaN(parsed) || parsed < 0) return acc;
    return acc + Math.round(parsed * 100);
  }, 0);
  return (totalPaise / 100).toFixed(2);
}

export function CreateInvoiceDrawer({ open, onClose, clients }: CreateInvoiceDrawerProps) {
  const queryClient = useQueryClient();

  const [clientOrg, setClientOrg] = useState("");
  const [billingType, setBillingType] = useState<BillingType>("RETAINER");
  const [fy, setFy] = useState("2026-27");
  const [issueDate, setIssueDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [dueDate, setDueDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 15);
    return d.toISOString().slice(0, 10);
  });
  const [sacCode, setSacCode] = useState("998221");
  const [taxAmount, setTaxAmount] = useState("1800.00");
  const [lineItems, setLineItems] = useState<InvoiceLineItem[]>([
    { description: "Monthly Retainer Professional Fee", amount: "10000.00" },
  ]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const subtotal = sumLineItemsRupees(lineItems);

  const mutation = useMutation({
    mutationFn: (payload: CreateFeeInvoicePayload) =>
      apiRequest<FeeInvoiceItem>("/billing/invoices/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setErrorMessage(null);
      void queryClient.invalidateQueries({ queryKey: ["billing"] });
      onClose();
    },
    onError: (err) => {
      setErrorMessage(
        err instanceof ApiClientError ? err.envelope.message : "Failed to create invoice."
      );
    },
  });

  const updateLineItem = (index: number, field: keyof InvoiceLineItem, value: string) => {
    setLineItems((prev) =>
      prev.map((item, i) => (i === index ? { ...item, [field]: value } : item))
    );
  };

  const applyStandardGst = () => {
    const paise = Math.round(Number.parseFloat(subtotal || "0") * 100);
    const gstPaise = Math.round(paise * 0.18);
    setTaxAmount((gstPaise / 100).toFixed(2));
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const targetClient = clientOrg || clients[0]?.id;
    if (!targetClient) {
      setErrorMessage("Please select a client organization.");
      return;
    }

    mutation.mutate({
      client_org: targetClient,
      billing_type: billingType,
      fy,
      issue_date: issueDate,
      due_date: dueDate,
      subtotal,
      tax_amount: taxAmount || "0.00",
      sac_code: sacCode,
      line_items_json: lineItems,
    });
  };

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Create Fee Invoice"
      subtitle="Draft retainer or milestone invoice using Decimal precision."
    >
      {errorMessage ? (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {errorMessage}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4">
        <FormField label="Client Organization" htmlFor="inv-client" required>
          <select
            id="inv-client"
            value={clientOrg || clients[0]?.id || ""}
            onChange={(e) => setClientOrg(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {clients.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </FormField>

        <div className="grid grid-cols-3 gap-3">
          <FormField label="Billing Type" htmlFor="inv-type">
            <select
              id="inv-type"
              value={billingType}
              onChange={(e) => setBillingType(e.target.value as BillingType)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="RETAINER">Retainer</option>
              <option value="MILESTONE">Milestone</option>
            </select>
          </FormField>

          <FormField label="FY" htmlFor="inv-fy">
            <select
              id="inv-fy"
              value={fy}
              onChange={(e) => setFy(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="2026-27">2026-27</option>
              <option value="2025-26">2025-26</option>
            </select>
          </FormField>

          <FormField label="SAC Code" htmlFor="inv-sac">
            <input
              id="inv-sac"
              type="text"
              value={sacCode}
              onChange={(e) => setSacCode(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </FormField>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <FormField label="Issue Date" htmlFor="inv-issue" required>
            <input
              id="inv-issue"
              type="date"
              required
              value={issueDate}
              onChange={(e) => setIssueDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <FormField label="Due Date" htmlFor="inv-due" required>
            <input
              id="inv-due"
              type="date"
              required
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>
        </div>

        {/* Line Items */}
        <div className="space-y-2.5 border-t border-slate-200 pt-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-slate-900">Line Items</span>
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                setLineItems((prev) => [...prev, { description: "", amount: "0.00" }])
              }
            >
              <Plus className="h-3.5 w-3.5" />
              Add Line
            </Button>
          </div>

          {lineItems.map((item, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <input
                type="text"
                required
                value={item.description}
                onChange={(e) => updateLineItem(idx, "description", e.target.value)}
                placeholder="Fee description"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={item.amount}
                onChange={(e) => updateLineItem(idx, "amount", e.target.value)}
                className="w-32 rounded-lg border border-slate-300 px-3 py-1.5 text-right font-mono text-sm"
              />
              {lineItems.length > 1 ? (
                <button
                  type="button"
                  onClick={() => setLineItems((prev) => prev.filter((_, i) => i !== idx))}
                  className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  aria-label="Remove line item"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              ) : null}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <div>
            <p className="text-xs text-slate-500">Subtotal (INR)</p>
            <p className="mt-1 font-mono text-base font-semibold text-slate-900">₹ {subtotal}</p>
          </div>

          <FormField label="GST / Tax Amount (INR)" htmlFor="inv-tax">
            <div className="flex gap-2">
              <input
                id="inv-tax"
                type="number"
                step="0.01"
                min="0"
                value={taxAmount}
                onChange={(e) => setTaxAmount(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-right font-mono text-sm"
              />
              <Button size="sm" variant="secondary" onClick={applyStandardGst}>
                18%
              </Button>
            </div>
          </FormField>
        </div>

        <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Creating..." : "Create Draft Invoice"}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}
