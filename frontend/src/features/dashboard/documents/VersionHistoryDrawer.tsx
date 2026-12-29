import { Download, History, Upload } from "lucide-react";
import { useState } from "react";

import { type BadgeTone, Button, Drawer, StatusBadge } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { DocumentRecord, DownloadUrlResponse, ScanStatus } from "@/types/documents";

interface VersionHistoryDrawerProps {
  document: DocumentRecord | null;
  onClose: () => void;
  onUploadNewVersion: (doc: DocumentRecord) => void;
}

export const SCAN_STATUS_TONES: Record<ScanStatus, BadgeTone> = {
  PENDING: "neutral",
  SCANNING: "warning",
  SAFE: "success",
  INFECTED: "danger",
  FAILED: "danger",
};

export function VersionHistoryDrawer({
  document,
  onClose,
  onUploadNewVersion,
}: VersionHistoryDrawerProps) {
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [downloadingVersionId, setDownloadingVersionId] = useState<string | null>(null);

  const handleDownload = async (documentId: string, versionId: string) => {
    setDownloadError(null);
    setDownloadingVersionId(versionId);
    try {
      const res = await apiRequest<DownloadUrlResponse>(
        `/documents/${documentId}/download/?version_id=${versionId}`
      );
      window.open(res.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setDownloadError(
        err instanceof ApiClientError ? err.envelope.message : "Download failed."
      );
    } finally {
      setDownloadingVersionId(null);
    }
  };

  return (
    <Drawer
      open={Boolean(document)}
      onClose={onClose}
      title={document?.title ?? "Version History"}
      subtitle={document ? `FY ${document.fy} • ${document.category}` : undefined}
    >
      {document ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <History className="h-4 w-4 text-brand-600" />
              <span>Versions ({document.versions.length})</span>
            </div>
            <Button
              size="sm"
              onClick={() => {
                onClose();
                onUploadNewVersion(document);
              }}
            >
              <Upload className="h-3.5 w-3.5" />
              New Version
            </Button>
          </div>

          {downloadError ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {downloadError}
            </div>
          ) : null}

          <div className="space-y-3">
            {document.versions.map((ver) => (
              <div
                key={ver.id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-slate-900">
                      v{ver.version_no} — {ver.original_filename}
                    </p>
                    <p className="mt-0.5 text-slate-500">
                      {(ver.file_size_bytes / 1024).toFixed(1)} KB • {ver.content_type}
                    </p>
                  </div>
                  <StatusBadge label={ver.scan_status} tone={SCAN_STATUS_TONES[ver.scan_status]} />
                </div>

                {ver.sha256_hash ? (
                  <p className="mt-2 truncate font-mono text-[11px] text-slate-500">
                    SHA-256: {ver.sha256_hash}
                  </p>
                ) : null}

                <div className="mt-3 flex items-center justify-between">
                  <span className="text-[11px] text-slate-500">
                    Uploaded {new Date(ver.created_at).toLocaleString()}
                  </span>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={ver.scan_status !== "SAFE" || downloadingVersionId === ver.id}
                    onClick={() => void handleDownload(document.id, ver.id)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    {downloadingVersionId === ver.id ? "Preparing..." : "Download"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </Drawer>
  );
}
