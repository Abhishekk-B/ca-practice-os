import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { EmptyState, LoadingSkeleton } from "@/components/ui/Primitives";
import { ScopedAssistantPanel } from "@/features/assistant/ScopedAssistantPanel";
import { apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

export function PortalAssistantPage() {
  const [selectedOrgId, setSelectedOrgId] = useState("");

  const orgsQuery = useQuery({
    queryKey: ["portal", "orgs-for-assistant"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=20"),
  });

  const orgs = orgsQuery.data?.results ?? [];
  const activeOrg = orgs.find((o) => o.id === selectedOrgId) ?? orgs[0] ?? null;

  if (orgsQuery.isLoading) {
    return <LoadingSkeleton className="h-96 w-full" />;
  }

  if (!activeOrg) {
    return (
      <EmptyState
        title="No linked client organization"
        description="Your account must be linked to a client organization to query the document assistant."
      />
    );
  }

  return (
    <div className="space-y-4">
      {orgs.length > 1 ? (
        <div className="flex justify-end">
          <select
            value={activeOrg.id}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Select organization for AI assistant"
          >
            {orgs.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      <ScopedAssistantPanel clientId={activeOrg.id} clientName={activeOrg.name} />
    </div>
  );
}
