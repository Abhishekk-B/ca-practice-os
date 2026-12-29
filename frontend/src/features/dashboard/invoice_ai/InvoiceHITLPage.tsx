import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, CheckCircle2, FileSearch, Sparkles } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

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
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import type { DocumentRecord, DownloadUrlResponse } from "@/types/documents";
import type {
  ExtractedInvoice,
  ExtractionStatus,
  ExtractInvoicePayload,
  VerifyExtractedInvoicePayload,
} from "@/types/invoiceAi";

const STATUS_TONES: Record<ExtractionStatus, BadgeTone> = {
  PROCESSING: "warning",
  READY: "info",
  NEEDS_REVIEW: "danger",
  VERIFIED: "success",
  FAILED: "danger",
};

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;

function toPaise(val: string): number {
  const num = Number.parseFloat(val || "0");
  return Number.isNaN(num) ? 0 : Math.round(num * 100);
}

export function InvoiceHITLPage() {
  const { clientId = "" } = useParams<{ clientId: string }>();
  const queryClient = useQueryClient();

  const [selectedVersionId, setSelectedVersionId] = useState("");
  const [selectedInvoiceId, setSelectedInvoiceId] = useState("");

  // Editable HITL form state
  const [vendorName, setVendorName] = useState("");
  const [vendorGstin, setVendorGstin] = useState("");
  const [invoiceNo, setInvoiceNo] = useState("");
  const [invoiceDate, setInvoiceDate] = useState("");
  const [taxableValue, setTaxableValue] = useState("0.00");
  const [cgst, setCgst] = useState("0.00");
  const [sgst, setSgst] = useState("0.00");
  const [igst, setIgst] = useState("0.00");
  const [grandTotal, setGrandTotal] = useState("0.00");
  const [actionError, setActionError] = useState<string | null>(null);

  const clientQuery = useQuery({
    queryKey: ["clients", "detail", clientId],
    queryFn: () => apiRequest<ClientOrganization>(`/clients/${clientId}/`),
    enabled: Boolean(clientId),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", clientId, "safe-for-ocr"],
    queryFn: () =>
      apiRequest<PaginatedResponse<DocumentRecord>>(
        `/documents/?client_org=${clientId}&page_size=100`
      ),
    enabled: Boolean(clientId),
  });

  const queueQuery = useQuery({
    queryKey: ["invoice-ai", "queue", clientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<ExtractedInvoice>>(
        `/invoices/extracted/?client_org=${clientId}&page_size=50`
      ),
    enabled: Boolean(clientId),
    refetchInterval: (query) => {
      const rows = query.state.data?.results ?? [];
      return rows.some((r) => r.status === "PROCESSING") ? 2000 : false;
    },
  });

  const safeVersions = useMemo(() => {
    const out: Array<{ versionId: string; label: string }> = [];
    for (const doc of docsQuery.data?.results ?? []) {
      for (const ver of doc.versions) {
        if (ver.scan_status === "SAFE") {
          out.push({
            versionId: ver.id,
            label: `${doc.title} (v${ver.version_no} — ${ver.original_filename})`,
          });
        }
      }
    }
    return out;
  }, [docsQuery.data]);

  const queue = queueQuery.data?.results ?? [];
  const activeInvoice =
    queue.find((inv) => inv.id === selectedInvoiceId) ?? queue[0] ?? null;

  useEffect(() => {
    if (!activeInvoice) return;
    setVendorName(activeInvoice.vendor_name);
    setVendorGstin(activeInvoice.vendor_gstin);
    setInvoiceNo(activeInvoice.invoice_no);
    setInvoiceDate(activeInvoice.invoice_date ?? "");
    setTaxableValue(activeInvoice.taxable_value);
    setCgst(activeInvoice.cgst);
    setSgst(activeInvoice.sgst);
    setIgst(activeInvoice.igst);
    setGrandTotal(activeInvoice.grand_total);
    setActionError(null);
  }, [activeInvoice]);

  const previewQuery = useQuery({
    queryKey: ["invoice-ai", "preview", activeInvoice?.document_id, activeInvoice?.document_version],
    queryFn: () =>
      apiRequest<DownloadUrlResponse>(
        `/documents/${activeInvoice!.document_id}/download/?version_id=${activeInvoice!.document_version}`
      ),
    enabled: Boolean(activeInvoice),
  });

  const extractMutation = useMutation({
    mutationFn: (payload: ExtractInvoicePayload) =>
      apiRequest<ExtractedInvoice>(`/clients/${clientId}/invoices/extract/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (created) => {
      setActionError(null);
      setSelectedInvoiceId(created.id);
      void queryClient.invalidateQueries({ queryKey: ["invoice-ai", "queue", clientId] });
    },
    onError: (err) => {
      setActionError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to start extraction."
      );
    },
  });

  const verifyMutation = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: VerifyExtractedInvoicePayload;
    }) =>
      apiRequest<ExtractedInvoice>(`/invoices/extracted/${id}/verify/`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["invoice-ai", "queue", clientId] });
    },
    onError: (err) => {
      setActionError(
        err instanceof ApiClientError ? err.envelope.message : "Verification failed."
      );
    },
  });

  const handleExtract = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const versionId = selectedVersionId || safeVersions[0]?.versionId;
    if (!versionId) return;
    extractMutation.mutate({ document_version_id: versionId });
  };

  const handleVerify = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeInvoice) return;
    verifyMutation.mutate({
      id: activeInvoice.id,
      payload: {
        vendor_name: vendorName,
        vendor_gstin: vendorGstin,
        invoice_no: invoiceNo,
        invoice_date: invoiceDate || null,
        taxable_value: taxableValue,
        cgst,
        sgst,
        igst,
        grand_total: grandTotal,
      },
    });
  };

  const expectedPaise =
    toPaise(taxableValue) + toPaise(cgst) + toPaise(sgst) + toPaise(igst);
  const actualPaise = toPaise(grandTotal);
  const hasMathMismatch = expectedPaise !== actualPaise;
  const hasGstinError = !GSTIN_REGEX.test(vendorGstin.trim().toUpperCase());

  const confidenceBorder = (field: string, forceError = false): string => {
    if (forceError) return "border-rose-500 bg-rose-50/50";
    const score = activeInvoice?.confidence_json[field];
    if (score !== undefined && score < 0.85) {
      return "border-amber-500 bg-amber-50/50";
    }
    return "border-slate-300 bg-white";
  };

  const previewUrl = previewQuery.data?.download_url ?? "";
  const isMockPreview = previewUrl.startsWith("https://mock-s3.local/");

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Link
            to="/dashboard/clients"
            className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Client CRM
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            Invoice Extraction (HITL) — {clientQuery.data?.name ?? "Client"}
          </h1>
          <p className="text-sm text-slate-600">
            OCR + Pydantic extraction with deterministic GSTIN &amp; arithmetic validation.
          </p>
        </div>

        <form onSubmit={handleExtract} className="flex items-center gap-2">
          <select
            value={selectedVersionId || safeVersions[0]?.versionId || ""}
            onChange={(e) => setSelectedVersionId(e.target.value)}
            className="w-72 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
            aria-label="Select SAFE document version to extract"
          >
            {safeVersions.length === 0 ? (
              <option value="">No SAFE scanned documents</option>
            ) : (
              safeVersions.map((v) => (
                <option key={v.versionId} value={v.versionId}>
                  {v.label}
                </option>
              ))
            )}
          </select>
          <Button
            type="submit"
            disabled={safeVersions.length === 0 || extractMutation.isPending}
          >
            <Sparkles className="h-4 w-4" />
            {extractMutation.isPending ? "Queuing..." : "Extract Invoice"}
          </Button>
        </form>
      </div>

      {actionError ? (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {actionError}
        </div>
      ) : null}

      {/* Extraction Queue */}
      <Card className="p-4">
        <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
          Extraction Queue ({queue.length})
        </h2>
        {queueQuery.isLoading ? (
          <LoadingSkeleton className="h-14 w-full" />
        ) : queue.length === 0 ? (
          <EmptyState
            icon={<FileSearch className="h-9 w-9" />}
            title="No invoice extractions yet"
            description="Select a SAFE document above and click Extract Invoice to start OCR + validation."
          />
        ) : (
          <div className="flex gap-3 overflow-x-auto pb-1">
            {queue.map((inv) => (
              <button
                key={inv.id}
                type="button"
                onClick={() => setSelectedInvoiceId(inv.id)}
                className={`min-w-56 rounded-xl border p-3 text-left text-xs transition-colors ${
                  activeInvoice?.id === inv.id
                    ? "border-brand-600 bg-brand-50/50"
                    : "border-slate-200 bg-white hover:border-slate-300"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-semibold text-slate-900">
                    {inv.invoice_no || inv.original_filename}
                  </span>
                  <StatusBadge label={inv.status} tone={STATUS_TONES[inv.status]} />
                </div>
                <p className="mt-1 truncate text-slate-500">{inv.vendor_name || "Extracting..."}</p>
                <p className="mt-1 font-mono text-slate-700">₹ {inv.grand_total}</p>
              </button>
            ))}
          </div>
        )}
      </Card>

      {/* Split-Screen HITL Verification UI */}
      {activeInvoice ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Left: Original Document Preview */}
          <Card className="flex min-h-[540px] flex-col overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Source Document Preview</h2>
                <p className="text-xs text-slate-500">{activeInvoice.original_filename}</p>
              </div>
              {previewUrl ? (
                <a
                  href={previewUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-medium text-brand-600 hover:text-brand-700"
                >
                  Open in Tab ↗
                </a>
              ) : null}
            </div>

            <div className="flex flex-1 items-center justify-center bg-slate-100 p-4">
              {previewQuery.isLoading ? (
                <LoadingSkeleton className="h-96 w-full" />
              ) : isMockPreview ? (
                <div className="max-w-md rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-600 shadow-sm">
                  <FileSearch className="mx-auto mb-3 h-10 w-10 text-brand-600" />
                  <p className="text-sm font-semibold text-slate-900">
                    {activeInvoice.original_filename}
                  </p>
                  <p className="mt-1">
                    Local Mock Object Storage active. Pre-signed preview URL generated cleanly (5m
                    TTL).
                  </p>
                  <p className="mt-2 break-all rounded bg-slate-50 p-2 font-mono text-[10px] text-slate-500">
                    {previewUrl}
                  </p>
                </div>
              ) : previewUrl ? (
                <iframe
                  title="Source Invoice Preview"
                  src={previewUrl}
                  className="h-[480px] w-full rounded-lg border border-slate-200 bg-white"
                />
              ) : (
                <p className="text-xs text-slate-500">Preview unavailable.</p>
              )}
            </div>
          </Card>

          {/* Right: Editable Structured Form */}
          <Card className="p-6">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Extracted Invoice Data</h2>
                <p className="text-xs text-slate-500">
                  Amber = low confidence (&lt;0.85) • Red = GSTIN or arithmetic error
                </p>
              </div>
              <StatusBadge
                label={activeInvoice.status}
                tone={STATUS_TONES[activeInvoice.status]}
              />
            </div>

            {activeInvoice.validation_errors_json.length > 0 ? (
              <div className="mt-4 space-y-1 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <div className="flex items-center gap-1.5 font-semibold">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>Deterministic Validation Flags</span>
                </div>
                <ul className="list-disc pl-5">
                  {activeInvoice.validation_errors_json.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <form onSubmit={handleVerify} className="mt-4 space-y-4">
              <FormField label="Vendor Name" htmlFor="hitl-vendor">
                <input
                  id="hitl-vendor"
                  type="text"
                  value={vendorName}
                  onChange={(e) => setVendorName(e.target.value)}
                  className={`w-full rounded-lg border px-3 py-2 text-sm ${confidenceBorder(
                    "vendor_name"
                  )}`}
                />
              </FormField>

              <div className="grid grid-cols-2 gap-3">
                <FormField
                  label="Vendor GSTIN (15-char)"
                  htmlFor="hitl-gstin"
                  error={hasGstinError ? "Must match 15-char Indian GSTIN format" : undefined}
                >
                  <input
                    id="hitl-gstin"
                    type="text"
                    maxLength={15}
                    value={vendorGstin}
                    onChange={(e) => setVendorGstin(e.target.value.toUpperCase())}
                    className={`w-full rounded-lg border px-3 py-2 font-mono text-sm uppercase ${confidenceBorder(
                      "vendor_gstin",
                      hasGstinError
                    )}`}
                  />
                </FormField>

                <FormField label="Invoice No." htmlFor="hitl-invno">
                  <input
                    id="hitl-invno"
                    type="text"
                    value={invoiceNo}
                    onChange={(e) => setInvoiceNo(e.target.value)}
                    className={`w-full rounded-lg border px-3 py-2 font-mono text-sm ${confidenceBorder(
                      "invoice_no"
                    )}`}
                  />
                </FormField>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <FormField label="Invoice Date" htmlFor="hitl-date">
                  <input
                    id="hitl-date"
                    type="date"
                    value={invoiceDate}
                    onChange={(e) => setInvoiceDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </FormField>

                <FormField label="Taxable Value (₹)" htmlFor="hitl-taxable">
                  <input
                    id="hitl-taxable"
                    type="number"
                    step="0.01"
                    value={taxableValue}
                    onChange={(e) => setTaxableValue(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-right font-mono text-sm"
                  />
                </FormField>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <FormField label="CGST (₹)" htmlFor="hitl-cgst">
                  <input
                    id="hitl-cgst"
                    type="number"
                    step="0.01"
                    value={cgst}
                    onChange={(e) => setCgst(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-right font-mono text-sm"
                  />
                </FormField>
                <FormField label="SGST (₹)" htmlFor="hitl-sgst">
                  <input
                    id="hitl-sgst"
                    type="number"
                    step="0.01"
                    value={sgst}
                    onChange={(e) => setSgst(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-right font-mono text-sm"
                  />
                </FormField>
                <FormField label="IGST (₹)" htmlFor="hitl-igst">
                  <input
                    id="hitl-igst"
                    type="number"
                    step="0.01"
                    value={igst}
                    onChange={(e) => setIgst(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-right font-mono text-sm"
                  />
                </FormField>
              </div>

              <FormField
                label="Grand Total (₹)"
                htmlFor="hitl-total"
                error={
                  hasMathMismatch
                    ? `Expected ₹ ${(expectedPaise / 100).toFixed(2)} (taxable + taxes)`
                    : undefined
                }
              >
                <input
                  id="hitl-total"
                  type="number"
                  step="0.01"
                  value={grandTotal}
                  onChange={(e) => setGrandTotal(e.target.value)}
                  className={`w-full rounded-lg border px-3 py-2 text-right font-mono text-sm font-semibold ${confidenceBorder(
                    "grand_total",
                    hasMathMismatch
                  )}`}
                />
              </FormField>

              <div className="flex items-center justify-between border-t border-slate-200 pt-4">
                <div className="text-xs text-slate-500">
                  {activeInvoice.verified_by_email
                    ? `Verified by ${activeInvoice.verified_by_email}`
                    : "Pending human sign-off"}
                </div>
                <Button
                  type="submit"
                  disabled={
                    activeInvoice.status === "PROCESSING" ||
                    verifyMutation.isPending ||
                    hasMathMismatch ||
                    hasGstinError
                  }
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {verifyMutation.isPending ? "Verifying..." : "Approve & Verify"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
