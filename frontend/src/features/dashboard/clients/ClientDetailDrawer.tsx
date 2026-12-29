import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus, Users } from "lucide-react";
import { type FormEvent, useState } from "react";

import {
  Button,
  Drawer,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ClientOnboardingPanel } from "@/features/dashboard/services/ClientOnboardingPanel";
import { ApiClientError, apiRequest } from "@/lib/api";
import type {
  ClientContact,
  ClientOrganization,
  CreateStaffAssignmentPayload,
  StaffClientAssignment,
} from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";

interface ClientDetailDrawerProps {
  client: ClientOrganization | null;
  onClose: () => void;
}

export function ClientDetailDrawer({ client, onClose }: ClientDetailDrawerProps) {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<"team" | "onboarding">("team");
  const [staffUserId, setStaffUserId] = useState("");
  const [assignmentRole, setAssignmentRole] = useState("ENGAGEMENT_STAFF");
  const [assignError, setAssignError] = useState<string | null>(null);

  const assignmentsQuery = useQuery({
    queryKey: ["clients", client?.id, "assignments"],
    queryFn: () =>
      apiRequest<PaginatedResponse<StaffClientAssignment>>(`/clients/${client!.id}/assignments/`),
    enabled: Boolean(client),
  });

  const contactsQuery = useQuery({
    queryKey: ["clients", client?.id, "contacts"],
    queryFn: () =>
      apiRequest<PaginatedResponse<ClientContact>>(`/clients/${client!.id}/contacts/`),
    enabled: Boolean(client),
  });

  const assignMutation = useMutation({
    mutationFn: (payload: CreateStaffAssignmentPayload) =>
      apiRequest<StaffClientAssignment>(`/clients/${client!.id}/assignments/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setAssignError(null);
      setStaffUserId("");
      void queryClient.invalidateQueries({ queryKey: ["clients", client?.id, "assignments"] });
    },
    onError: (err) => {
      setAssignError(
        err instanceof ApiClientError ? err.envelope.message : "Unable to assign staff member."
      );
    },
  });

  const handleAssignSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!client) return;
    assignMutation.mutate({
      staff_user_id: staffUserId.trim(),
      assignment_role: assignmentRole,
    });
  };

  return (
    <Drawer
      open={Boolean(client)}
      onClose={onClose}
      title={client?.name ?? "Client Details"}
      subtitle={client ? `${client.entity_type} • Status: ${client.status}` : undefined}
    >
      {client ? (
        <div className="space-y-5">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
            <button
              type="button"
              onClick={() => setActiveTab("team")}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                activeTab === "team" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              Team &amp; Contacts
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("onboarding")}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                activeTab === "onboarding"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600"
              }`}
            >
              Services &amp; Onboarding
            </button>
          </div>

          {activeTab === "onboarding" ? (
            <ClientOnboardingPanel clientId={client.id} />
          ) : (
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs">
                <div>
                  <span className="text-slate-500">PAN:</span>{" "}
                  <span className="font-mono font-medium text-slate-900">{client.pan || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-500">GSTIN:</span>{" "}
                  <span className="font-mono font-medium text-slate-900">
                    {client.gstin || "—"}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">TAN:</span>{" "}
                  <span className="font-mono font-medium text-slate-900">{client.tan || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-500">CIN:</span>{" "}
                  <span className="font-mono font-medium text-slate-900">{client.cin || "—"}</span>
                </div>
              </div>

              <section className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <Users className="h-4 w-4 text-brand-600" />
                  <h3 className="text-sm font-semibold text-slate-900">Client Contacts</h3>
                </div>
                {contactsQuery.isLoading ? (
                  <LoadingSkeleton className="h-14 w-full" />
                ) : contactsQuery.data && contactsQuery.data.results.length > 0 ? (
                  <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
                    {contactsQuery.data.results.map((c) => (
                      <div
                        key={c.id}
                        className="flex items-center justify-between px-3 py-2.5 text-xs"
                      >
                        <div>
                          <p className="font-medium text-slate-900">{c.full_name}</p>
                          <p className="text-slate-500">{c.email}</p>
                        </div>
                        {c.is_primary ? <StatusBadge label="Primary" tone="info" /> : null}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No contacts recorded.</p>
                )}
              </section>

              <section className="space-y-3 border-t border-slate-200 pt-5">
                <div className="flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-brand-600" />
                  <h3 className="text-sm font-semibold text-slate-900">Staff Assignments</h3>
                </div>

                {assignmentsQuery.isLoading ? (
                  <LoadingSkeleton className="h-16 w-full" />
                ) : assignmentsQuery.data && assignmentsQuery.data.results.length > 0 ? (
                  <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
                    {assignmentsQuery.data.results.map((a) => (
                      <div
                        key={a.id}
                        className="flex items-center justify-between px-3 py-2.5 text-xs"
                      >
                        <div>
                          <p className="font-medium text-slate-900">{a.staff_name}</p>
                          <p className="text-slate-500">{a.staff_email}</p>
                        </div>
                        <StatusBadge
                          label={a.assignment_role}
                          tone={a.is_active ? "success" : "neutral"}
                        />
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No CA staff assigned yet.</p>
                )}

                {assignError ? (
                  <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                    {assignError}
                  </p>
                ) : null}

                <form onSubmit={handleAssignSubmit} className="space-y-3 rounded-lg bg-slate-50 p-3">
                  <FormField label="Staff User UUID" htmlFor="assign-staff-id" required>
                    <input
                      id="assign-staff-id"
                      type="text"
                      required
                      value={staffUserId}
                      onChange={(e) => setStaffUserId(e.target.value)}
                      placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs"
                    />
                  </FormField>
                  <FormField label="Engagement Role" htmlFor="assign-role">
                    <select
                      id="assign-role"
                      value={assignmentRole}
                      onChange={(e) => setAssignmentRole(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                    >
                      <option value="ENGAGEMENT_STAFF">Engagement Staff</option>
                      <option value="PREPARER">Preparer (Article)</option>
                      <option value="REVIEWER">Reviewer (Manager)</option>
                      <option value="ENGAGEMENT_PARTNER">Engagement Partner</option>
                    </select>
                  </FormField>
                  <Button type="submit" size="sm" disabled={assignMutation.isPending}>
                    {assignMutation.isPending ? "Assigning..." : "Assign Staff"}
                  </Button>
                </form>
              </section>
            </div>
          )}
        </div>
      ) : null}
    </Drawer>
  );
}
