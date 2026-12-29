import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Plus } from "lucide-react";
import { type FormEvent, useState } from "react";

import {
  Button,
  Card,
  Drawer,
  EmptyState,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ClientOnboardingPanel } from "@/features/dashboard/services/ClientOnboardingPanel";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  type CreateServiceCatalogPayload,
  type FeeType,
  SERVICE_CATEGORY_LABELS,
  type ServiceCatalogItem,
  type ServiceCategory,
  type ServiceFrequency,
} from "@/types/services";

export function ServicesPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const isPartner = user?.role === "MANAGING_PARTNER" || user?.role === "PARTNER";

  const [selectedClientId, setSelectedClientId] = useState<string>("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState<ServiceCategory>("GST");
  const [frequency, setFrequency] = useState<ServiceFrequency>("MONTHLY");
  const [feeType, setFeeType] = useState<FeeType>("RETAINER");
  const [checklistText, setChecklistText] = useState(
    "Collect KYC & registration certificates\nVerify portal credentials"
  );
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const catalogQuery = useQuery({
    queryKey: ["services", "catalog"],
    queryFn: () => apiRequest<PaginatedResponse<ServiceCatalogItem>>("/services/catalog/?page_size=100"),
  });

  const clientsQuery = useQuery({
    queryKey: ["clients", "for-onboarding"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=100"),
  });

  const createServiceMutation = useMutation({
    mutationFn: (payload: CreateServiceCatalogPayload) =>
      apiRequest<ServiceCatalogItem>("/services/catalog/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setFormError(null);
      setName("");
      setDescription("");
      setDrawerOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["services", "catalog"] });
    },
    onError: (err) => {
      setFormError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to create service."
      );
    },
  });

  const handleCreateService = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const defaultChecklist = checklistText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    createServiceMutation.mutate({
      name,
      category,
      frequency,
      default_fee_type: feeType,
      default_checklist_json: defaultChecklist,
      description,
      is_active: true,
    });
  };

  const services = catalogQuery.data?.results ?? [];
  const clients = clientsQuery.data?.results ?? [];
  const activeClientId = selectedClientId || clients[0]?.id || "";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Services &amp; Onboarding</h1>
          <p className="text-sm text-slate-600">
            Firm service catalog, client subscriptions, and interactive onboarding checklists.
          </p>
        </div>
        {isPartner ? (
          <Button onClick={() => setDrawerOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Service
          </Button>
        ) : null}
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Service Catalog Management Table */}
        <div className="lg:col-span-3">
          <Card className="overflow-hidden">
            <div className="border-b border-slate-200 px-5 py-4">
              <h2 className="text-base font-semibold text-slate-900">Service Catalog</h2>
            </div>

            {catalogQuery.isLoading ? (
              <div className="space-y-3 p-5">
                <LoadingSkeleton className="h-10 w-full" />
                <LoadingSkeleton className="h-10 w-full" />
              </div>
            ) : services.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<Briefcase className="h-9 w-9" />}
                  title="No services configured"
                  description="Partners can add firm services with default onboarding checklist items."
                />
              </div>
            ) : (
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Service</th>
                    <th className="px-4 py-3">Frequency</th>
                    <th className="px-4 py-3">Fee Type</th>
                    <th className="px-4 py-3">Checklist</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {services.map((svc) => (
                    <tr key={svc.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-900">{svc.name}</p>
                        <p className="text-xs text-slate-500">
                          {SERVICE_CATEGORY_LABELS[svc.category]}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge label={svc.frequency} tone="info" />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">{svc.default_fee_type}</td>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {svc.default_checklist_json.length} steps
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </div>

        {/* Client Onboarding Checklist Panel */}
        <Card className="p-5 lg:col-span-2">
          <h2 className="text-base font-semibold text-slate-900">Client Onboarding</h2>
          <div className="mt-3 mb-4">
            <select
              value={activeClientId}
              onChange={(e) => setSelectedClientId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              aria-label="Select client for onboarding"
            >
              {clients.length === 0 ? (
                <option value="">No accessible clients</option>
              ) : (
                clients.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))
              )}
            </select>
          </div>

          {activeClientId ? (
            <ClientOnboardingPanel clientId={activeClientId} />
          ) : (
            <p className="text-xs text-slate-500">Select a client to manage onboarding.</p>
          )}
        </Card>
      </div>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title="Add Service to Catalog"
        subtitle="Define service frequency, fee model, and default onboarding checklist."
      >
        {formError ? (
          <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            {formError}
          </div>
        ) : null}

        <form onSubmit={handleCreateService} className="space-y-4">
          <FormField label="Service Name" htmlFor="svc-name" required>
            <input
              id="svc-name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Monthly GST Reconciliation & Return"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Category" htmlFor="svc-cat">
              <select
                id="svc-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value as ServiceCategory)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {Object.entries(SERVICE_CATEGORY_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Frequency" htmlFor="svc-freq">
              <select
                id="svc-freq"
                value={frequency}
                onChange={(e) => setFrequency(e.target.value as ServiceFrequency)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="MONTHLY">Monthly</option>
                <option value="QUARTERLY">Quarterly</option>
                <option value="ANNUAL">Annual</option>
                <option value="ONE_TIME">One-Time</option>
              </select>
            </FormField>
          </div>

          <FormField label="Default Fee Type" htmlFor="svc-fee">
            <select
              id="svc-fee"
              value={feeType}
              onChange={(e) => setFeeType(e.target.value as FeeType)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="RETAINER">Retainer</option>
              <option value="MILESTONE">Milestone</option>
              <option value="FIXED">Fixed</option>
              <option value="HOURLY">Hourly</option>
            </select>
          </FormField>

          <FormField label="Default Onboarding Checklist (one item per line)" htmlFor="svc-chk">
            <textarea
              id="svc-chk"
              rows={4}
              value={checklistText}
              onChange={(e) => setChecklistText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <FormField label="Description" htmlFor="svc-desc">
            <textarea
              id="svc-desc"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
            <Button variant="secondary" onClick={() => setDrawerOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createServiceMutation.isPending}>
              {createServiceMutation.isPending ? "Saving..." : "Create Service"}
            </Button>
          </div>
        </form>
      </Drawer>
    </div>
  );
}
