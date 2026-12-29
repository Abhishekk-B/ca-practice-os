import { useQuery } from "@tanstack/react-query";
import { Download, FileText, Upload } from "lucide-react";
import { useState } from "react";

import {
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { DocumentUploadDrawer } from "@/features/dashboard/documents/DocumentUploadDrawer";
import { SCAN_STATUS_TONES } from "@/features/dashboard/documents/VersionHistoryDrawer";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  DOCUMENT_CATEGORY_LABELS,
  type DocumentRecord,
  type DownloadUrlResponse,
} from "@/types/documents";

export function PortalDocumentsPage() {
  const [selectedOrgId, setSelectedOrgId] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const orgsQuery = useQuery({
    queryKey: ["portal", "orgs-for-docs"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=50"),
  });

  const activeClientId = selectedOrgId || orgsQuery.data?.results[0]?.id || "";

  const docsQuery = useQuery({
    queryKey: ["documents", activeClientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<DocumentRecord>>(
        `/documents/?client_org=${activeClientId}&page_size=100`
      ),
    enabled: Boolean(activeClientId),
    refetchInterval: (query) => {
      const docs = query.state.data?.results ?? [];
      const scanning = docs.some((doc) =>
        doc.versions.some((v) => v.scan_status === "PENDING" || v.scan_status === "SCANNING")
      );
      return scanning ? 3000 : false;
    },
  });

  const handleDownload = async (doc: DocumentRecord) => {
    const latest = doc.versions[0];
    if (!latest) return;
    setDownloadError(null);
    try {
      const res = await apiRequest<DownloadUrlResponse>(
        `/documents/${doc.id}/download/?version_id=${latest.id}`
      );
      window.open(res.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setDownloadError(
        err instanceof ApiClientError ? err.envelope.message : "Download failed."
      );
    }
  };

  const orgs = orgsQuery.data?.results ?? [];
  const docs = docsQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Document Exchange</h2>
          <p className="text-sm text-slate-600">
            Upload requested records and download finalized filings once virus-scanned.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {orgs.length > 1 ? (
            <select
              value={activeClientId}
              onChange={(e) => setSelectedOrgId(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              aria-label="Select organization"
            >
              {orgs.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>
          ) : null}

          <Button disabled={!activeClientId} onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" />
            Upload Document
          </Button>
        </div>
      </div>

      {downloadError ? (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {downloadError}
        </div>
      ) : null}

      {docsQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-12 w-full" />
          <LoadingSkeleton className="h-12 w-full" />
        </Card>
      ) : docs.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-10 w-10" />}
          title="No documents shared yet"
          description="Upload documents requested by your CA team or check back for finalized filings."
        />
      ) : (
        <Card className="overflow-hidden">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Document</th>
                <th className="px-4 py-3">FY / Category</th>
                <th className="px-4 py-3">Version</th>
                <th className="px-4 py-3">Security Scan</th>
                <th className="px-4 py-3 text-right">Download</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {docs.map((doc) => {
                const latest = doc.versions[0];
                const scanStatus = latest?.scan_status ?? "PENDING";
                return (
                  <tr key={doc.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{doc.title}</p>
                      <p className="text-xs text-slate-500">{latest?.original_filename ?? "—"}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      FY {doc.fy} • {DOCUMENT_CATEGORY_LABELS[doc.category]}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {latest ? `v${latest.version_no}` : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge label={scanStatus} tone={SCAN_STATUS_TONES[scanStatus]} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button
                        size="sm"
                        disabled={!latest || scanStatus !== "SAFE"}
                        onClick={() => void handleDownload(doc)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {activeClientId ? (
        <DocumentUploadDrawer
          open={uploadOpen}
          onClose={() => setUploadOpen(false)}
          clientId={activeClientId}
        />
      ) : null}
    </div>
  );
}
