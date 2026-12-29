import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileSpreadsheet, Play } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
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
import { ApiClientError, apiDownloadBlob, apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  type GSTReconRun,
  RECON_MATCH_LABELS,
  type ReconMatchStatus,
} from "@/types/gstRecon";

const MATCH_TONES: Record<ReconMatchStatus, BadgeTone> = {
  EXACT_MATCH: "success",
  TOLERANCE_MATCH: "info",
  VALUE_DATE_MISMATCH: "warning",
  MISSING_IN_PORTAL: "danger",
  MISSING_IN_BOOKS: "danger",
};

export function GSTReconPage() {
  const { clientId = "" } = useParams<{ clientId: string }>();
  const queryClient = useQueryClient();

  const [period, setPeriod] = useState("2026-04");
  const [tolerance, setTolerance] = useState("2.00");
  const [booksFile, setBooksFile] = useState<File | null>(null);
  const [portalFile, setPortalFile] = useState<File | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [matchFilter, setMatchFilter] = useState<ReconMatchStatus | "ALL">("ALL");
  const [runError, setRunError] = useState<string | null>(null);

  const clientQuery = useQuery({
    queryKey: ["clients", "detail", clientId],
    queryFn: () => apiRequest<ClientOrganization>(`/clients/${clientId}/`),
    enabled: Boolean(clientId),
  });

  const runsQuery = useQuery({
    queryKey: ["gst-recon", "runs", clientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<GSTReconRun>>(`/gst-recon/runs/?client_org=${clientId}`),
    enabled: Boolean(clientId),
  });

  const activeRunId = selectedRunId || runsQuery.data?.results[0]?.id || "";

  const runDetailQuery = useQuery({
    queryKey: ["gst-recon", "run-detail", activeRunId],
    queryFn: () => apiRequest<GSTReconRun>(`/gst-recon/runs/${activeRunId}/`),
    enabled: Boolean(activeRunId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "PENDING" || status === "PROCESSING" ? 2000 : false;
    },
  });

  const startMutation = useMutation({
    mutationFn: (formData: FormData) =>
      apiRequest<GSTReconRun>(`/clients/${clientId}/gst-recon/runs/`, {
        method: "POST",
        body: formData,
      }),
    onSuccess: (createdRun) => {
      setRunError(null);
      setBooksFile(null);
      setPortalFile(null);
      setSelectedRunId(createdRun.id);
      void queryClient.invalidateQueries({ queryKey: ["gst-recon", "runs", clientId] });
    },
    onError: (err) => {
      setRunError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to start GST reconciliation."
      );
    },
  });

  const handleStart = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!booksFile && !portalFile) {
      setRunError("Upload at least a Purchase Register or Portal Export file.");
      return;
    }
    const formData = new FormData();
    formData.append("period", period);
    formData.append("tolerance_amount", tolerance || "2.00");
    if (booksFile) formData.append("books_file", booksFile);
    if (portalFile) formData.append("portal_file", portalFile);
    startMutation.mutate(formData);
  };

  const activeRun = runDetailQuery.data;
  const counts = activeRun?.summary_json.counts;

  const filteredItems = useMemo(() => {
    const items = activeRun?.items ?? [];
    if (matchFilter === "ALL") return items;
    return items.filter((item) => item.match_status === matchFilter);
  }, [activeRun, matchFilter]);

  const handleExport = async (fmt: "csv" | "xlsx") => {
    if (!activeRun) return;
    setRunError(null);
    try {
      await apiDownloadBlob(
        `/gst-recon/runs/${activeRun.id}/export/?export_format=${fmt}`,
        `gst_recon_${activeRun.period}.${fmt}`
      );
    } catch (err) {
      setRunError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <Link
          to="/dashboard/clients"
          className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Client CRM
        </Link>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">
          GST Reconciliation — {clientQuery.data?.name ?? "Client"}
        </h1>
        <p className="text-sm text-slate-600">
          Deterministic 4-pass waterfall matching Purchase Register against Portal GSTR-2B export.
        </p>
      </div>

      {/* Upload & Run Form */}
      <Card className="p-6">
        <h2 className="text-base font-semibold text-slate-900">Start New Reconciliation Run</h2>
        {runError ? (
          <div className="mt-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{runError}</div>
        ) : null}

        <form onSubmit={handleStart} className="mt-4 grid gap-4 md:grid-cols-4">
          <FormField label="Return Period" htmlFor="recon-period" required>
            <input
              id="recon-period"
              type="text"
              required
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              placeholder="2026-04"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <FormField label="Rounding Tolerance (₹)" htmlFor="recon-tol" required>
            <input
              id="recon-tol"
              type="number"
              step="0.01"
              min="0"
              required
              value={tolerance}
              onChange={(e) => setTolerance(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </FormField>

          <FormField label="Purchase Register (CSV/XLSX)" htmlFor="recon-books">
            <input
              id="recon-books"
              type="file"
              accept=".csv,.xlsx,.xlsm"
              onChange={(e) => setBooksFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </FormField>

          <FormField label="Portal GSTR-2B (JSON/XLSX)" htmlFor="recon-portal">
            <input
              id="recon-portal"
              type="file"
              accept=".json,.xlsx,.xlsm,.csv"
              onChange={(e) => setPortalFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </FormField>

          <div className="flex items-center justify-between md:col-span-4">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span>Previous runs:</span>
              <select
                value={activeRunId}
                onChange={(e) => setSelectedRunId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs"
                aria-label="Select reconciliation run"
              >
                {(runsQuery.data?.results ?? []).length === 0 ? (
                  <option value="">No runs yet</option>
                ) : (
                  runsQuery.data?.results.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.period} ({r.status}) — {new Date(r.created_at).toLocaleDateString()}
                    </option>
                  ))
                )}
              </select>
            </div>

            <Button type="submit" disabled={startMutation.isPending}>
              <Play className="h-4 w-4" />
              {startMutation.isPending ? "Queuing..." : "Run 4-Pass Reconciliation"}
            </Button>
          </div>
        </form>
      </Card>

      {/* Run Summary & Results */}
      {runDetailQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-10 w-1/3" />
          <LoadingSkeleton className="h-24 w-full" />
        </Card>
      ) : !activeRun ? (
        <EmptyState
          icon={<FileSpreadsheet className="h-10 w-10" />}
          title="No GST reconciliation run selected"
          description="Upload a Purchase Register and Portal GSTR-2B export above to run matching."
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold text-slate-900">
                Run Period: {activeRun.period}
              </h2>
              <StatusBadge
                label={activeRun.status}
                tone={
                  activeRun.status === "COMPLETED"
                    ? "success"
                    : activeRun.status === "FAILED"
                    ? "danger"
                    : "warning"
                }
              />
            </div>

            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={activeRun.status !== "COMPLETED"}
                onClick={() => void handleExport("csv")}
              >
                <Download className="h-3.5 w-3.5" />
                Export Discrepancies (CSV)
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={activeRun.status !== "COMPLETED"}
                onClick={() => void handleExport("xlsx")}
              >
                <Download className="h-3.5 w-3.5" />
                Export Excel
              </Button>
            </div>
          </div>

          {/* 5 KPI Cards */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {(
              [
                ["EXACT_MATCH", "Exact Match", "text-emerald-700"],
                ["TOLERANCE_MATCH", "Matched w/ Tolerance", "text-brand-700"],
                ["VALUE_DATE_MISMATCH", "Mismatched", "text-amber-700"],
                ["MISSING_IN_PORTAL", "Missing in Portal", "text-rose-700"],
                ["MISSING_IN_BOOKS", "Missing in Books", "text-rose-700"],
              ] as const
            ).map(([key, label, colorClass]) => (
              <Card key={key} className="p-4">
                <p className="text-xs font-medium text-slate-500">{label}</p>
                <p className={`mt-1 text-2xl font-bold ${colorClass}`}>
                  {counts?.[key] ?? 0}
                </p>
              </Card>
            ))}
          </div>

          {/* Discrepancy Filter + Side-by-Side Table */}
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <span className="text-sm font-semibold text-slate-900">
                Line-Level Results ({filteredItems.length})
              </span>
              <select
                value={matchFilter}
                onChange={(e) => setMatchFilter(e.target.value as ReconMatchStatus | "ALL")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                aria-label="Filter match status"
              >
                <option value="ALL">All Match Statuses</option>
                {Object.entries(RECON_MATCH_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Supplier GSTIN</th>
                    <th className="px-4 py-3">Books (Inv / Tax / Total)</th>
                    <th className="px-4 py-3">Portal (Inv / Tax / Total)</th>
                    <th className="px-4 py-3">Diff Highlights</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {filteredItems.map((item) => {
                    const b = item.books_data_json;
                    const p = item.portal_data_json;
                    const gstin = b.supplier_gstin || p.supplier_gstin || "—";
                    const diffEntries = Object.entries(item.diff_json);
                    return (
                      <tr key={item.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <StatusBadge
                            label={RECON_MATCH_LABELS[item.match_status]}
                            tone={MATCH_TONES[item.match_status]}
                          />
                        </td>
                        <td className="px-4 py-3 font-mono text-slate-800">{gstin}</td>
                        <td className="px-4 py-3">
                          {b.invoice_no ? (
                            <div>
                              <span className="font-mono font-medium">{b.invoice_no}</span> • Tax: ₹
                              {b.total_tax} • Total: ₹{b.grand_total}
                            </div>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          {p.invoice_no ? (
                            <div>
                              <span className="font-mono font-medium">{p.invoice_no}</span> • Tax: ₹
                              {p.total_tax} • Total: ₹{p.grand_total}
                            </div>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          {diffEntries.length === 0 ? (
                            <span className="text-emerald-700">No variance</span>
                          ) : (
                            <div className="space-y-1">
                              {diffEntries.map(([field, val]) => (
                                <div key={field} className="text-amber-800">
                                  <span className="font-semibold">{field}:</span>{" "}
                                  {typeof val === "string"
                                    ? val
                                    : `Books ${val.books} vs Portal ${val.portal}${
                                        val.delta ? ` (Δ ${val.delta})` : ""
                                      }`}
                                </div>
                              ))}
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
