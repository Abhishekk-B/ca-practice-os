import { useQuery } from "@tanstack/react-query";
import { Building2 } from "lucide-react";

import { Card, LoadingSkeleton, StatusBadge } from "@/components/ui/Primitives";
import { MFASetupCard } from "@/features/auth/MFASetupCard";
import { apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

export function PortalHomePage() {
  const orgsQuery = useQuery({
    queryKey: ["portal", "client-orgs"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/"),
  });

  return (
    <div className="space-y-6">
      <MFASetupCard />

      <Card className="p-6">
        <div className="flex items-center gap-2.5">
          <Building2 className="h-5 w-5 text-brand-600" />
          <h2 className="text-base font-semibold text-slate-900">Your Linked Organizations</h2>
        </div>

        {orgsQuery.isLoading ? (
          <div className="mt-4 space-y-2">
            <LoadingSkeleton className="h-10 w-full" />
            <LoadingSkeleton className="h-10 w-full" />
          </div>
        ) : orgsQuery.data && orgsQuery.data.results.length > 0 ? (
          <div className="mt-4 divide-y divide-slate-200">
            {orgsQuery.data.results.map((org) => (
              <div key={org.id} className="flex items-center justify-between py-3">
                <div>
                  <p className="text-sm font-medium text-slate-900">{org.name}</p>
                  <p className="text-xs text-slate-500">
                    PAN: {org.pan || "—"} • GSTIN: {org.gstin || "—"}
                  </p>
                </div>
                <StatusBadge label={org.status} tone="info" />
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-3 text-sm text-slate-500">
            No client organizations are linked to this account yet.
          </p>
        )}
      </Card>
    </div>
  );
}
