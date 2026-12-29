import { useQuery } from "@tanstack/react-query";
import { FolderLock, Users } from "lucide-react";
import { Link } from "react-router-dom";

import { Card, LoadingSkeleton } from "@/components/ui/Primitives";
import { MFASetupCard } from "@/features/auth/MFASetupCard";
import { apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import type { DocumentRecord } from "@/types/documents";

export function DashboardHomePage() {
  const clientsQuery = useQuery({
    queryKey: ["clients", "summary"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=5"),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", "summary"],
    queryFn: () => apiRequest<PaginatedResponse<DocumentRecord>>("/documents/?page_size=5"),
  });

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="grid gap-6 md:grid-cols-2">
        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Accessible Clients
              </p>
              {clientsQuery.isLoading ? (
                <LoadingSkeleton className="mt-2 h-8 w-16" />
              ) : (
                <p className="mt-1 text-3xl font-bold text-slate-900">
                  {clientsQuery.data?.count ?? 0}
                </p>
              )}
            </div>
            <Users className="h-8 w-8 text-brand-600" />
          </div>
          <Link
            to="/dashboard/clients"
            className="mt-4 inline-block text-sm font-medium text-brand-600 hover:text-brand-700"
          >
            Open Client CRM →
          </Link>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Vault Documents
              </p>
              {docsQuery.isLoading ? (
                <LoadingSkeleton className="mt-2 h-8 w-16" />
              ) : (
                <p className="mt-1 text-3xl font-bold text-slate-900">
                  {docsQuery.data?.count ?? 0}
                </p>
              )}
            </div>
            <FolderLock className="h-8 w-8 text-brand-600" />
          </div>
          <Link
            to="/dashboard/documents"
            className="mt-4 inline-block text-sm font-medium text-brand-600 hover:text-brand-700"
          >
            Open Document Vault →
          </Link>
        </Card>
      </div>

      <MFASetupCard />
    </div>
  );
}
