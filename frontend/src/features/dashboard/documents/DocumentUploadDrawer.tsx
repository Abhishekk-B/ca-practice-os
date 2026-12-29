import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, UploadCloud } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button, Drawer, FormField } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import {
  type ConfirmUploadPayload,
  type ConfirmUploadResponse,
  DOCUMENT_CATEGORY_LABELS,
  type DocumentCategory,
  type DocumentRecord,
  type UploadUrlRequestPayload,
  type UploadUrlResponse,
} from "@/types/documents";

interface DocumentUploadDrawerProps {
  open: boolean;
  onClose: () => void;
  clientId: string;
  targetDocument?: DocumentRecord | null;
}

async function computeSha256Hex(file: File): Promise<string> {
  if (!window.crypto?.subtle) return "";
  const buffer = await file.arrayBuffer();
  const digest = await window.crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function uploadFileToPresignedUrl(
  uploadUrl: string,
  file: File,
  onProgress: (percent: number) => void
): Promise<void> {
  // Local dev mock S3 URLs do not have a live bucket listener; simulate progress cleanly.
  if (uploadUrl.startsWith("https://mock-s3.local/")) {
    onProgress(55);
    return new Promise((resolve) => {
      setTimeout(() => {
        onProgress(100);
        resolve();
      }, 250);
    });
  }

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", uploadUrl, true);
    xhr.setRequestHeader("Content-Type", file.type || "application/octet-stream");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress(100);
        resolve();
      } else {
        reject(new Error(`Object storage returned HTTP ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error("Network error uploading file to storage."));
    xhr.send(file);
  });
}

export function DocumentUploadDrawer({
  open,
  onClose,
  clientId,
  targetDocument = null,
}: DocumentUploadDrawerProps) {
  const queryClient = useQueryClient();

  const [fy, setFy] = useState(targetDocument?.fy ?? "2025-26");
  const [category, setCategory] = useState<DocumentCategory>(
    targetDocument?.category ?? "GST"
  );
  const [title, setTitle] = useState(targetDocument?.title ?? "");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [stage, setStage] = useState<"idle" | "requesting" | "uploading" | "confirming" | "done">(
    "idle"
  );
  const [progress, setProgress] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const resetAndClose = () => {
    setSelectedFile(null);
    setProgress(0);
    setStage("idle");
    setErrorMessage(null);
    onClose();
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedFile) {
      setErrorMessage("Please select a file to upload.");
      return;
    }

    setErrorMessage(null);
    try {
      setStage("requesting");
      setProgress(10);
      const sha256 = await computeSha256Hex(selectedFile);

      const step1Payload: UploadUrlRequestPayload = {
        fy: targetDocument?.fy ?? fy,
        category: targetDocument?.category ?? category,
        title: targetDocument?.title ?? title,
        filename: selectedFile.name,
        content_type: selectedFile.type || "application/pdf",
        file_size_bytes: selectedFile.size,
        sha256_hash: sha256,
        document_id: targetDocument?.id ?? null,
      };

      const step1 = await apiRequest<UploadUrlResponse>(
        `/clients/${clientId}/documents/upload-url/`,
        {
          method: "POST",
          body: JSON.stringify(step1Payload),
        }
      );

      setStage("uploading");
      await uploadFileToPresignedUrl(step1.upload_url, selectedFile, (pct) => {
        setProgress(Math.max(15, Math.min(90, pct)));
      });

      setStage("confirming");
      const confirmPayload: ConfirmUploadPayload = {
        version_id: step1.version.id,
        sha256_hash: sha256,
      };
      await apiRequest<ConfirmUploadResponse>(
        `/documents/${step1.document_id}/confirm-upload/`,
        {
          method: "POST",
          body: JSON.stringify(confirmPayload),
        }
      );

      setProgress(100);
      setStage("done");
      await queryClient.invalidateQueries({ queryKey: ["documents", clientId] });
      setTimeout(() => resetAndClose(), 600);
    } catch (err) {
      setStage("idle");
      setProgress(0);
      if (err instanceof ApiClientError) {
        setErrorMessage(err.envelope.message);
      } else if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Document upload failed.");
      }
    }
  };

  const isBusy = stage !== "idle" && stage !== "done";

  return (
    <Drawer
      open={open}
      onClose={isBusy ? () => undefined : resetAndClose}
      title={targetDocument ? `Upload New Version — ${targetDocument.title}` : "Upload Document"}
      subtitle="2-step direct upload to quarantine storage followed by async ClamAV scanning."
    >
      {errorMessage ? (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {errorMessage}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4">
        {!targetDocument ? (
          <>
            <div className="grid grid-cols-2 gap-4">
              <FormField label="Financial Year" htmlFor="doc-fy" required>
                <select
                  id="doc-fy"
                  value={fy}
                  onChange={(e) => setFy(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="2026-27">FY 2026-27</option>
                  <option value="2025-26">FY 2025-26</option>
                  <option value="2024-25">FY 2024-25</option>
                  <option value="2023-24">FY 2023-24</option>
                </select>
              </FormField>

              <FormField label="Category" htmlFor="doc-cat" required>
                <select
                  id="doc-cat"
                  value={category}
                  onChange={(e) => setCategory(e.target.value as DocumentCategory)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {Object.entries(DOCUMENT_CATEGORY_LABELS).map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </FormField>
            </div>

            <FormField label="Document Title" htmlFor="doc-title" required>
              <input
                id="doc-title"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="GSTR-3B Return - April 2025"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </FormField>
          </>
        ) : null}

        <FormField label="Select File (PDF, PNG, JPEG, CSV, XLSX, JSON)" htmlFor="doc-file" required>
          <label
            htmlFor="doc-file"
            className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-8 text-center hover:border-brand-500"
          >
            <UploadCloud className="h-8 w-8 text-brand-600" />
            <span className="mt-2 text-sm font-medium text-slate-800">
              {selectedFile ? selectedFile.name : "Choose a file from your computer"}
            </span>
            <span className="mt-1 text-xs text-slate-500">
              {selectedFile
                ? `${(selectedFile.size / 1024).toFixed(1)} KB • ${selectedFile.type || "unknown"}`
                : "Uploaded directly to encrypted quarantine prefix"}
            </span>
            <input
              id="doc-file"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.csv,.xls,.xlsx,.json"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="sr-only"
            />
          </label>
        </FormField>

        {stage !== "idle" ? (
          <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between text-xs font-medium text-slate-700">
              <span className="inline-flex items-center gap-1.5">
                {stage === "done" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : null}
                {stage === "requesting" && "Step 1/3: Requesting quarantine upload URL..."}
                {stage === "uploading" && "Step 2/3: Uploading directly to object storage..."}
                {stage === "confirming" && "Step 3/3: Triggering ClamAV scan..."}
                {stage === "done" && "Upload confirmed and queued for scan!"}
              </span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-200">
              <div
                className="h-full bg-brand-600 transition-all duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        ) : null}

        <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
          <Button variant="secondary" onClick={resetAndClose} disabled={isBusy}>
            Cancel
          </Button>
          <Button type="submit" disabled={isBusy}>
            {isBusy ? "Uploading..." : "Start Secure Upload"}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}
