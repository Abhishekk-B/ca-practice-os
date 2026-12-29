import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare, Plus, Square } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button, LoadingSkeleton, StatusBadge } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { PaginatedResponse } from "@/types/common";
import type {
  ClientServiceSubscription,
  OnboardingChecklistItem,
  ServiceCatalogItem,
  SubscribeClientServicePayload,
  ToggleChecklistPayload,
} from "@/types/services";

interface ClientOnboardingPanelProps {
  clientId: string;
}

export function ClientOnboardingPanel({ clientId }: ClientOnboardingPanelProps) {
  const queryClient = useQueryClient();
  const [selectedServiceId, setSelectedServiceId] = useState("");
  const [subscribeError, setSubscribeError] = useState<string | null>(null);

  const catalogQuery = useQuery({
    queryKey: ["services", "catalog"],
    queryFn: () => apiRequest<PaginatedResponse<ServiceCatalogItem>>("/services/catalog/?page_size=100"),
  });

  const subscriptionsQuery = useQuery({
    queryKey: ["services", "subscriptions", clientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<ClientServiceSubscription>>(
        `/clients/${clientId}/subscriptions/`
      ),
    enabled: Boolean(clientId),
  });

  const checklistQuery = useQuery({
    queryKey: ["services", "checklists", clientId],
    queryFn: () =>
      apiRequest<PaginatedResponse<OnboardingChecklistItem>>(
        `/services/checklists/?client_org=${clientId}&page_size=100`
      ),
    enabled: Boolean(clientId),
  });

  const subscribeMutation = useMutation({
    mutationFn: (payload: SubscribeClientServicePayload) =>
      apiRequest<ClientServiceSubscription>(`/clients/${clientId}/subscriptions/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setSubscribeError(null);
      setSelectedServiceId("");
      void queryClient.invalidateQueries({ queryKey: ["services", "subscriptions", clientId] });
      void queryClient.invalidateQueries({ queryKey: ["services", "checklists", clientId] });
    },
    onError: (err) => {
      setSubscribeError(
        err instanceof ApiClientError ? err.envelope.message : "Unable to subscribe service."
      );
    },
  });

  const toggleMutation = useMutation({
    mutationFn: ({ itemId, payload }: { itemId: string; payload: ToggleChecklistPayload }) =>
      apiRequest<OnboardingChecklistItem>(`/services/checklists/${itemId}/toggle/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["services", "checklists", clientId] });
    },
  });

  const handleSubscribe = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedServiceId) return;
    subscribeMutation.mutate({ service_id: selectedServiceId });
  };

  const subscriptions = subscriptionsQuery.data?.results ?? [];
  const checklistItems = checklistQuery.data?.results ?? [];
  const completedCount = checklistItems.filter((item) => item.is_completed).length;

  return (
    <div className="space-y-5">
      {/* Subscriptions */}
      <section className="space-y-2.5">
        <h3 className="text-sm font-semibold text-slate-900">Active Service Subscriptions</h3>

        {subscriptionsQuery.isLoading ? (
          <LoadingSkeleton className="h-12 w-full" />
        ) : subscriptions.length === 0 ? (
          <p className="text-xs text-slate-500">No services subscribed yet.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {subscriptions.map((sub) => (
              <StatusBadge
                key={sub.id}
                label={`${sub.service_name} (${sub.start_date})`}
                tone={sub.is_active ? "success" : "neutral"}
              />
            ))}
          </div>
        )}

        {subscribeError ? (
          <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{subscribeError}</p>
        ) : null}

        <form onSubmit={handleSubscribe} className="flex gap-2">
          <select
            value={selectedServiceId}
            onChange={(e) => setSelectedServiceId(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            aria-label="Select service to subscribe"
          >
            <option value="">Subscribe client to a service...</option>
            {(catalogQuery.data?.results ?? []).map((svc) => (
              <option key={svc.id} value={svc.id}>
                {svc.name} ({svc.frequency})
              </option>
            ))}
          </select>
          <Button
            type="submit"
            size="sm"
            disabled={!selectedServiceId || subscribeMutation.isPending}
          >
            <Plus className="h-3.5 w-3.5" />
            {subscribeMutation.isPending ? "Adding..." : "Subscribe"}
          </Button>
        </form>
      </section>

      {/* Onboarding Checklist */}
      <section className="space-y-2.5 border-t border-slate-200 pt-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">Onboarding Checklist</h3>
          <span className="text-xs text-slate-500">
            {completedCount} / {checklistItems.length} completed
          </span>
        </div>

        {checklistQuery.isLoading ? (
          <LoadingSkeleton className="h-20 w-full" />
        ) : checklistItems.length === 0 ? (
          <p className="text-xs text-slate-500">
            Subscribe the client to a service above to initialize default onboarding items.
          </p>
        ) : (
          <div className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
            {checklistItems.map((item) => (
              <button
                key={item.id}
                type="button"
                disabled={toggleMutation.isPending}
                onClick={() =>
                  toggleMutation.mutate({
                    itemId: item.id,
                    payload: { is_completed: !item.is_completed },
                  })
                }
                className="flex w-full items-start gap-3 px-3.5 py-2.5 text-left text-xs hover:bg-slate-50"
              >
                {item.is_completed ? (
                  <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                ) : (
                  <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                )}
                <div className="min-w-0 flex-1">
                  <p
                    className={`font-medium ${
                      item.is_completed ? "text-slate-400 line-through" : "text-slate-800"
                    }`}
                  >
                    {item.title}
                  </p>
                  {item.completed_by_email ? (
                    <p className="text-[11px] text-slate-400">
                      Completed by {item.completed_by_email}
                    </p>
                  ) : null}
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
