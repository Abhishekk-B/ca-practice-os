import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { LoadingSkeleton } from "@/components/ui/Primitives";
import { ScopedAssistantPanel } from "@/features/assistant/ScopedAssistantPanel";
import { apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";

export function AssistantPage() {
  const { clientId = "" } = useParams<{ clientId: string }>();

  const clientQuery = useQuery({
    queryKey: ["clients", "detail", clientId],
    queryFn: () => apiRequest<ClientOrganization>(`/clients/${clientId}/`),
    enabled: Boolean(clientId),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <Link
        to="/dashboard/clients"
        className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Client CRM
      </Link>

      {clientQuery.isLoading ? (
        <LoadingSkeleton className="h-96 w-full" />
      ) : (
        <ScopedAssistantPanel
          clientId={clientId}
          clientName={clientQuery.data?.name ?? "Client Organization"}
        />
      )}
    </div>
  );
}
