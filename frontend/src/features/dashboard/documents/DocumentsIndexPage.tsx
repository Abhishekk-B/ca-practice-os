import { useQuery } from "@tanstack/react-query";
import { FolderLock } from "lucide-react";
import { Link } from "react-router-dom";

import { Card, EmptyState, LoadingSkeleton, StatusBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/api";
import { type ClientOrganization, ENTITY_TYPE_LABELS } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

export function DocumentsIndexPage() {
  const clientsQuery = useQuery({
    queryKey: ["clients", "vault-picker"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=50"),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Vault</h1>
        <p className="text-sm text-slate-600">
          Select an authorized client organization to browse FY folders and manage secure uploads.
        </p>
      </div>

      {clientsQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-10 w-full" />
          <LoadingSkeleton className="h-10 w-full" />
        </Card>
      ) : !clientsQuery.data || clientsQuery.data.results.length === 0 ? (
        <EmptyState
          icon={<FolderLock className="h-10 w-10" />}
          title="No accessible client vaults"
          description="Ask a Partner to assign you to a client organization before accessing its vault."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {clientsQuery.data.results.map((client) => (
            <Link key={client.id} to={`/dashboard/clients/${client.id}/documents`}>
              <Card className="p-5 transition-colors hover:border-brand-500">
                <div className="flex items-start justify-between gap-2">
                  <FolderLock className="h-5 w-5 text-brand-600" />
                  <StatusBadge label={client.status} tone="info" />
                </div>
                <h2 className="mt-3 text-sm font-semibold text-slate-900">{client.name}</h2>
                <p className="mt-1 text-xs text-slate-500">
                  {ENTITY_TYPE_LABELS[client.entity_type]}
                </p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
