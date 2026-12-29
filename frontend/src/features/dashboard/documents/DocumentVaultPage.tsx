import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  Download,
  FileText,
  Folder,
  FolderOpen,
  History,
  Upload,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { DocumentUploadDrawer } from "@/features/dashboard/documents/DocumentUploadDrawer";
import {
  SCAN_STATUS_TONES,
  VersionHistoryDrawer,
} from "@/features/dashboard/documents/VersionHistoryDrawer";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  DOCUMENT_CATEGORY_LABELS,
  type DocumentCategory,
  type DocumentRecord,
  type DownloadUrlResponse,
} from "@/types/documents";

export function DocumentVaultPage() {
  const { clientId = "" } = useParams<{ clientId: string }>();
  const [selectedFy, setSelectedFy] = useState<string>("ALL");
  const [selectedCategory, setSelectedCategory] = useState<DocumentCategory | "ALL">("ALL");
  const [expandedFys, setExpandedFys] = useState<Record<string, boolean>>({});
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadTargetDoc, setUploadTargetDoc] = useState<DocumentRecord | null>(null);
  const [historyDoc, setHistoryDoc] = useState<DocumentRecord | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const clientQuery = useQuery({
    queryKey: ["clients", "detail", clientId],
    queryFn: () => apiRequest<ClientOrganization>(`/clients/${clientId}/`),
    enabled: Boolean(clientId),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", clientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<DocumentRecord>>(
        `/documents/?client_org=${clientId}&page_size=100`
      ),
    enabled: Boolean(clientId),
    refetchInterval: (query) => {
      const docs = query.state.data?.results ?? [];
      const hasPendingScan = docs.some((doc) =>
        doc.versions.some((v) => v.scan_status === "PENDING" || v.scan_status === "SCANNING")
      );
      return hasPendingScan ? 3000 : false;
    },
  });

  const folderTree = useMemo(() => {
    const map = new Map<string, Map<DocumentCategory, DocumentRecord[]>>();
    for (const doc of docsQuery.data?.results ?? []) {
      let catMap = map.get(doc.fy);
      if (!catMap) {
        catMap = new Map<DocumentCategory, DocumentRecord[]>();
        map.set(doc.fy, catMap);
      }
      const list = catMap.get(doc.category) ?? [];
      list.push(doc);
      catMap.set(doc.category, list);
    }
    return Array.from(map.entries()).sort((a, b) => b[0].localeCompare(a[0]));
  }, [docsQuery.data]);

  const visibleDocuments = useMemo(() => {
    return (docsQuery.data?.results ?? []).filter((doc) => {
      if (selectedFy !== "ALL" && doc.fy !== selectedFy) return false;
      if (selectedCategory !== "ALL" && doc.category !== selectedCategory) return false;
      return true;
    });
  }, [docsQuery.data, selectedCategory, selectedFy]);

  const handleQuickDownload = async (doc: DocumentRecord) => {
    const latest = doc.versions[0];
    if (!latest) return;
    setActionError(null);
    try {
      const res = await apiRequest<DownloadUrlResponse>(
        `/documents/${doc.id}/download/?version_id=${latest.id}`
      );
      window.open(res.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.envelope.message : "Download failed.");
    }
  };

  const toggleFy = (fy: string) => {
    setExpandedFys((prev) => ({ ...prev, [fy]: !(prev[fy] ?? true) }));
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            to="/dashboard/clients"
            className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Client CRM
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            {clientQuery.data?.name ?? "Document Vault"}
          </h1>
          <p className="text-sm text-slate-600">
            Organized by Financial Year &amp; Category • Pre-signed 5-minute downloads after
            ClamAV verification.
          </p>
        </div>

        <Button
          onClick={() => {
            setUploadTargetDoc(null);
            setUploadOpen(true);
          }}
        >
          <Upload className="h-4 w-4" />
          Upload Document
        </Button>
      </div>

      {actionError ? (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {actionError}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-4">
        {/* Folder Tree (FY -> Category -> Document) */}
        <Card className="p-4 lg:col-span-1">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Folder Tree
            </h2>
            <button
              type="button"
              onClick={() => {
                setSelectedFy("ALL");
                setSelectedCategory("ALL");
              }}
              className="text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              Show All
            </button>
          </div>

          {docsQuery.isLoading ? (
            <div className="space-y-2">
              <LoadingSkeleton className="h-6 w-full" />
              <LoadingSkeleton className="h-6 w-4/5" />
            </div>
          ) : folderTree.length === 0 ? (
            <p className="text-xs text-slate-500">No folders yet. Upload a document to start.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {folderTree.map(([fy, catMap]) => {
                const isOpen = expandedFys[fy] ?? true;
                return (
                  <div key={fy} className="space-y-1">
                    <button
                      type="button"
                      onClick={() => {
                        toggleFy(fy);
                        setSelectedFy(fy);
                        setSelectedCategory("ALL");
                      }}
                      className={`flex w-full items-center gap-1.5 rounded-md px-2 py-1.5 text-left font-semibold ${
                        selectedFy === fy && selectedCategory === "ALL"
                          ? "bg-brand-50 text-brand-700"
                          : "text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      {isOpen ? (
                        <ChevronDown className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5" />
                      )}
                      {isOpen ? (
                        <FolderOpen className="h-4 w-4 text-amber-500" />
                      ) : (
                        <Folder className="h-4 w-4 text-amber-500" />
                      )}
                      <span>FY {fy}</span>
                    </button>

                    {isOpen ? (
                      <div className="ml-5 space-y-0.5 border-l border-slate-200 pl-2">
                        {Array.from(catMap.entries()).map(([cat, docs]) => (
                          <button
                            key={cat}
                            type="button"
                            onClick={() => {
                              setSelectedFy(fy);
                              setSelectedCategory(cat);
                            }}
                            className={`flex w-full items-center justify-between rounded-md px-2 py-1 text-left ${
                              selectedFy === fy && selectedCategory === cat
                                ? "bg-brand-50 font-medium text-brand-700"
                                : "text-slate-600 hover:bg-slate-100"
                            }`}
                          >
                            <span className="truncate">{DOCUMENT_CATEGORY_LABELS[cat]}</span>
                            <span className="text-[11px] text-slate-400">{docs.length}</span>
                          </button>
                        ))}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        {/* Document List */}
        <div className="lg:col-span-3">
          {docsQuery.isLoading ? (
            <Card className="space-y-3 p-6">
              <LoadingSkeleton className="h-12 w-full" />
              <LoadingSkeleton className="h-12 w-full" />
            </Card>
          ) : visibleDocuments.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-10 w-10" />}
              title="No documents in this folder"
              description="Upload a client document to store it under quarantine and run automatic virus scanning."
              action={
                <Button
                  onClick={() => {
                    setUploadTargetDoc(null);
                    setUploadOpen(true);
                  }}
                >
                  <Upload className="h-4 w-4" />
                  Upload Document
                </Button>
              }
            />
          ) : (
            <Card className="overflow-hidden">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Document</th>
                    <th className="px-4 py-3">FY / Category</th>
                    <th className="px-4 py-3">Latest Version</th>
                    <th className="px-4 py-3">Scan Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {visibleDocuments.map((doc) => {
                    const latest = doc.versions[0];
                    const scanStatus = latest?.scan_status ?? "PENDING";
                    return (
                      <tr key={doc.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <p className="font-medium text-slate-900">{doc.title}</p>
                          <p className="text-xs text-slate-500">
                            {latest?.original_filename ?? "No file uploaded"}
                          </p>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          <div>FY {doc.fy}</div>
                          <div className="text-slate-400">
                            {DOCUMENT_CATEGORY_LABELS[doc.category]}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700">
                          {latest ? `v${latest.version_no}` : "—"}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge label={scanStatus} tone={SCAN_STATUS_TONES[scanStatus]} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-2">
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => setHistoryDoc(doc)}
                            >
                              <History className="h-3.5 w-3.5" />
                              Versions ({doc.versions.length})
                            </Button>
                            <Button
                              size="sm"
                              disabled={!latest || scanStatus !== "SAFE"}
                              onClick={() => void handleQuickDownload(doc)}
                            >
                              <Download className="h-3.5 w-3.5" />
                              Download
                            </Button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </Card>
          )}
        </div>
      </div>

      <DocumentUploadDrawer
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        clientId={clientId}
        targetDocument={uploadTargetDoc}
      />

      <VersionHistoryDrawer
        document={historyDoc}
        onClose={() => setHistoryDoc(null)}
        onUploadNewVersion={(doc) => {
          setUploadTargetDoc(doc);
          setUploadOpen(true);
        }}
      />
    </div>
  );
}
