import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  Building2,
  FileSearch,
  FileSpreadsheet,
  FolderLock,
  Layers,
  Pencil,
  Plus,
  Search,
  UserCheck,
} from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import {
  type BadgeTone,
  Button,
  Card,
  EmptyState,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ClientDetailDrawer } from "@/features/dashboard/clients/ClientDetailDrawer";
import { ClientFormDrawer } from "@/features/dashboard/clients/ClientFormDrawer";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import {
  CLIENT_STATUS_LABELS,
  type ClientGroup,
  type ClientOrganization,
  type ClientStatus,
  type CreateClientGroupPayload,
  ENTITY_TYPE_LABELS,
  type EntityType,
} from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

const STATUS_TONES: Record<ClientStatus, BadgeTone> = {
  PROSPECT: "warning",
  ONBOARDING: "info",
  ACTIVE: "success",
  DORMANT: "neutral",
  OFFBOARDED: "danger",
};

export function ClientsPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const search = useAuthStore((state) => state.clientSearch);
  const statusFilter = useAuthStore((state) => state.clientStatusFilter);
  const entityFilter = useAuthStore((state) => state.clientEntityFilter);
  const setSearch = useAuthStore((state) => state.setClientSearch);
  const setStatusFilter = useAuthStore((state) => state.setClientStatusFilter);
  const setEntityFilter = useAuthStore((state) => state.setClientEntityFilter);

  const [activeTab, setActiveTab] = useState<"organizations" | "groups">("organizations");
  const [formOpen, setFormOpen] = useState(false);
  const [editingClient, setEditingClient] = useState<ClientOrganization | null>(null);
  const [detailClient, setDetailClient] = useState<ClientOrganization | null>(null);
  const [groupName, setGroupName] = useState("");
  const [groupNotes, setGroupNotes] = useState("");
  const [groupError, setGroupError] = useState<string | null>(null);

  const isPartner = user?.role === "MANAGING_PARTNER" || user?.role === "PARTNER";

  const queryParams = useMemo(() => {
    const params = new URLSearchParams();
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (entityFilter !== "ALL") params.set("entity_type", entityFilter);
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }, [entityFilter, statusFilter]);

  const clientsQuery = useQuery({
    queryKey: ["clients", "list", statusFilter, entityFilter],
    queryFn: () =>
      apiRequest<PaginatedResponse<ClientOrganization>>(`/clients/${queryParams}`),
  });

  const groupsQuery = useQuery({
    queryKey: ["clients", "groups"],
    queryFn: () => apiRequest<PaginatedResponse<ClientGroup>>("/clients/groups/"),
  });

  const createGroupMutation = useMutation({
    mutationFn: (payload: CreateClientGroupPayload) =>
      apiRequest<ClientGroup>("/clients/groups/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setGroupError(null);
      setGroupName("");
      setGroupNotes("");
      void queryClient.invalidateQueries({ queryKey: ["clients", "groups"] });
    },
    onError: (err) => {
      setGroupError(err instanceof ApiClientError ? err.envelope.message : "Failed to create group.");
    },
  });

  const filteredClients = useMemo(() => {
    const rows = clientsQuery.data?.results ?? [];
    const term = search.trim().toLowerCase();
    if (!term) return rows;
    return rows.filter(
      (c) =>
        c.name.toLowerCase().includes(term) ||
        c.pan.toLowerCase().includes(term) ||
        c.gstin.toLowerCase().includes(term) ||
        c.email.toLowerCase().includes(term)
    );
  }, [clientsQuery.data, search]);

  const handleGroupSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    createGroupMutation.mutate({ name: groupName, notes: groupNotes });
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Client CRM</h1>
          <p className="text-sm text-slate-600">
            Role-scoped client organizations, statutory identifiers, groups, and staff assignments.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setActiveTab("organizations")}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                activeTab === "organizations"
                  ? "bg-brand-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Organizations
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("groups")}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                activeTab === "groups"
                  ? "bg-brand-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Client Groups
            </button>
          </div>

          {isPartner && activeTab === "organizations" ? (
            <Button
              onClick={() => {
                setEditingClient(null);
                setFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              New Client
            </Button>
          ) : null}
        </div>
      </div>

      {activeTab === "organizations" ? (
        <>
          <Card className="p-4">
            <div className="grid gap-3 md:grid-cols-3">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name, PAN, GSTIN, or email..."
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-brand-500 focus:outline-none"
                />
              </div>

              <select
                value={entityFilter}
                onChange={(e) => setEntityFilter(e.target.value as EntityType | "ALL")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                aria-label="Filter by entity type"
              >
                <option value="ALL">All Entity Types</option>
                {Object.entries(ENTITY_TYPE_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as ClientStatus | "ALL")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                aria-label="Filter by status"
              >
                <option value="ALL">All Statuses</option>
                {Object.entries(CLIENT_STATUS_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          </Card>

          {clientsQuery.isLoading ? (
            <Card className="space-y-3 p-6">
              <LoadingSkeleton className="h-10 w-full" />
              <LoadingSkeleton className="h-10 w-full" />
              <LoadingSkeleton className="h-10 w-full" />
            </Card>
          ) : filteredClients.length === 0 ? (
            <EmptyState
              icon={<Building2 className="h-10 w-10" />}
              title="No matching client organizations"
              description="Adjust your search/filters or ask a Partner to onboard or assign a client organization."
            />
          ) : (
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Organization</th>
                      <th className="px-4 py-3">Constitution</th>
                      <th className="px-4 py-3">PAN / GSTIN</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 bg-white">
                    {filteredClients.map((client) => (
                      <tr key={client.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <p className="font-medium text-slate-900">{client.name}</p>
                          <p className="text-xs text-slate-500">
                            {client.group_name ? `Group: ${client.group_name}` : client.email || "—"}
                          </p>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {ENTITY_TYPE_LABELS[client.entity_type]}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-700">
                          <div>{client.pan || "—"}</div>
                          <div className="text-slate-500">{client.gstin || "—"}</div>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            label={CLIENT_STATUS_LABELS[client.status]}
                            tone={STATUS_TONES[client.status]}
                          />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                            <Link
                              to={`/dashboard/clients/${client.id}/documents`}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              <FolderLock className="h-3.5 w-3.5" />
                              Vault
                            </Link>
                            <Link
                              to={`/dashboard/clients/${client.id}/gst-recon`}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              <FileSpreadsheet className="h-3.5 w-3.5" />
                              Recon
                            </Link>
                            <Link
                              to={`/dashboard/clients/${client.id}/invoices`}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              <FileSearch className="h-3.5 w-3.5" />
                              OCR
                            </Link>
                            <Link
                              to={`/dashboard/clients/${client.id}/assistant`}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              <Bot className="h-3.5 w-3.5" />
                              AI
                            </Link>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => setDetailClient(client)}
                            >
                              <UserCheck className="h-3.5 w-3.5" />
                              Team
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setEditingClient(client);
                                setFormOpen(true);
                              }}
                              aria-label={`Edit ${client.name}`}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-6 lg:col-span-2">
            <div className="mb-4 flex items-center gap-2">
              <Layers className="h-5 w-5 text-brand-600" />
              <h2 className="text-base font-semibold text-slate-900">Client Groups</h2>
            </div>

            {groupsQuery.isLoading ? (
              <LoadingSkeleton className="h-24 w-full" />
            ) : groupsQuery.data && groupsQuery.data.results.length > 0 ? (
              <div className="divide-y divide-slate-200">
                {groupsQuery.data.results.map((g) => (
                  <div key={g.id} className="py-3">
                    <p className="text-sm font-medium text-slate-900">{g.name}</p>
                    <p className="text-xs text-slate-500">{g.notes || "No group notes."}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No client groups configured yet.</p>
            )}
          </Card>

          {isPartner ? (
            <Card className="p-6">
              <h2 className="text-base font-semibold text-slate-900">Create Client Group</h2>
              {groupError ? (
                <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {groupError}
                </p>
              ) : null}
              <form onSubmit={handleGroupSubmit} className="mt-4 space-y-3">
                <FormField label="Group Name" htmlFor="grp-name" required>
                  <input
                    id="grp-name"
                    type="text"
                    required
                    value={groupName}
                    onChange={(e) => setGroupName(e.target.value)}
                    placeholder="Mehta Industrial Group"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </FormField>
                <FormField label="Notes" htmlFor="grp-notes">
                  <textarea
                    id="grp-notes"
                    rows={3}
                    value={groupNotes}
                    onChange={(e) => setGroupNotes(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </FormField>
                <Button type="submit" disabled={createGroupMutation.isPending}>
                  {createGroupMutation.isPending ? "Creating..." : "Create Group"}
                </Button>
              </form>
            </Card>
          ) : null}
        </div>
      )}

      <ClientFormDrawer
        open={formOpen}
        onClose={() => setFormOpen(false)}
        editingClient={editingClient}
        groups={groupsQuery.data?.results ?? []}
      />

      <ClientDetailDrawer client={detailClient} onClose={() => setDetailClient(null)} />
    </div>
  );
}
