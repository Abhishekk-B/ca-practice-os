import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";

import { Button, Drawer, FormField } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import {
  CLIENT_STATUS_LABELS,
  type ClientGroup,
  type ClientOrganization,
  type ClientOrganizationPayload,
  type ClientStatus,
  ENTITY_TYPE_LABELS,
  type EntityType,
} from "@/types/clients";

interface ClientFormDrawerProps {
  open: boolean;
  onClose: () => void;
  editingClient: ClientOrganization | null;
  groups: ClientGroup[];
}

export function ClientFormDrawer({
  open,
  onClose,
  editingClient,
  groups,
}: ClientFormDrawerProps) {
  const queryClient = useQueryClient();

  const [name, setName] = useState("");
  const [group, setGroup] = useState<string>("");
  const [entityType, setEntityType] = useState<EntityType>("PVT_LTD");
  const [status, setStatus] = useState<ClientStatus>("ACTIVE");
  const [pan, setPan] = useState("");
  const [gstin, setGstin] = useState("");
  const [tan, setTan] = useState("");
  const [cin, setCin] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[] | string>>({});

  useEffect(() => {
    if (!open) return;
    setErrorMessage(null);
    setFieldErrors({});
    if (editingClient) {
      setName(editingClient.name);
      setGroup(editingClient.group ?? "");
      setEntityType(editingClient.entity_type);
      setStatus(editingClient.status);
      setPan(editingClient.pan);
      setGstin(editingClient.gstin);
      setTan(editingClient.tan);
      setCin(editingClient.cin);
      setEmail(editingClient.email);
      setPhone(editingClient.phone);
      setNotes(editingClient.notes);
    } else {
      setName("");
      setGroup("");
      setEntityType("PVT_LTD");
      setStatus("ACTIVE");
      setPan("");
      setGstin("");
      setTan("");
      setCin("");
      setEmail("");
      setPhone("");
      setNotes("");
    }
  }, [editingClient, open]);

  const mutation = useMutation({
    mutationFn: (payload: ClientOrganizationPayload) => {
      if (editingClient) {
        return apiRequest<ClientOrganization>(`/clients/${editingClient.id}/`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      }
      return apiRequest<ClientOrganization>("/clients/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["clients"] });
      onClose();
    },
    onError: (err) => {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.envelope.message);
        setFieldErrors(err.envelope.field_errors);
      } else {
        setErrorMessage("Failed to save client organization.");
      }
    },
  });

  const getFieldError = (key: string): string | undefined => {
    const val = fieldErrors[key];
    if (Array.isArray(val)) return val[0];
    return typeof val === "string" ? val : undefined;
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate({
      group: group || null,
      name,
      entity_type: entityType,
      status,
      pan,
      gstin,
      tan,
      cin,
      email,
      phone,
      notes,
    });
  };

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={editingClient ? `Edit ${editingClient.name}` : "New Client Organization"}
      subtitle="Statutory identifiers are validated and audited automatically."
    >
      {errorMessage ? (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {errorMessage}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4">
        <FormField label="Organization Name" htmlFor="cli-name" error={getFieldError("name")} required>
          <input
            id="cli-name"
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </FormField>

        <div className="grid grid-cols-2 gap-4">
          <FormField label="Entity Type" htmlFor="cli-entity" required>
            <select
              id="cli-entity"
              value={entityType}
              onChange={(e) => setEntityType(e.target.value as EntityType)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {Object.entries(ENTITY_TYPE_LABELS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </FormField>

          <FormField label="Status" htmlFor="cli-status" required>
            <select
              id="cli-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as ClientStatus)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {Object.entries(CLIENT_STATUS_LABELS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </FormField>
        </div>

        <FormField label="Client Group" htmlFor="cli-group">
          <select
            id="cli-group"
            value={group}
            onChange={(e) => setGroup(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">No Group</option>
            {groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </FormField>

        <div className="grid grid-cols-2 gap-4">
          <FormField label="PAN" htmlFor="cli-pan" error={getFieldError("pan")}>
            <input
              id="cli-pan"
              type="text"
              maxLength={10}
              value={pan}
              onChange={(e) => setPan(e.target.value.toUpperCase())}
              placeholder="ABCDE1234F"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm uppercase"
            />
          </FormField>

          <FormField label="GSTIN" htmlFor="cli-gstin" error={getFieldError("gstin")}>
            <input
              id="cli-gstin"
              type="text"
              maxLength={15}
              value={gstin}
              onChange={(e) => setGstin(e.target.value.toUpperCase())}
              placeholder="27ABCDE1234F1Z5"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm uppercase"
            />
          </FormField>

          <FormField label="TAN" htmlFor="cli-tan">
            <input
              id="cli-tan"
              type="text"
              maxLength={10}
              value={tan}
              onChange={(e) => setTan(e.target.value.toUpperCase())}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm uppercase"
            />
          </FormField>

          <FormField label="CIN / LLPIN" htmlFor="cli-cin">
            <input
              id="cli-cin"
              type="text"
              maxLength={21}
              value={cin}
              onChange={(e) => setCin(e.target.value.toUpperCase())}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm uppercase"
            />
          </FormField>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <FormField label="Primary Email" htmlFor="cli-email" error={getFieldError("email")}>
            <input
              id="cli-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <FormField label="Phone" htmlFor="cli-phone">
            <input
              id="cli-phone"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>
        </div>

        <FormField label="Internal Notes" htmlFor="cli-notes">
          <textarea
            id="cli-notes"
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </FormField>

        <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving..." : editingClient ? "Save Changes" : "Create Client"}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}
