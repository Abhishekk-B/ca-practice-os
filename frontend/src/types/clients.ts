export type EntityType =
  | "PROPRIETORSHIP"
  | "PARTNERSHIP"
  | "LLP"
  | "PVT_LTD"
  | "PUBLIC_LTD"
  | "HUF"
  | "TRUST"
  | "SOCIETY"
  | "INDIVIDUAL"
  | "OTHER";

export type ClientStatus =
  | "PROSPECT"
  | "ONBOARDING"
  | "ACTIVE"
  | "DORMANT"
  | "OFFBOARDED";

export const ENTITY_TYPE_LABELS: Record<EntityType, string> = {
  PROPRIETORSHIP: "Sole Proprietorship",
  PARTNERSHIP: "Partnership Firm",
  LLP: "LLP",
  PVT_LTD: "Private Limited",
  PUBLIC_LTD: "Public Limited",
  HUF: "HUF",
  TRUST: "Trust / NGO",
  SOCIETY: "Co-op Society",
  INDIVIDUAL: "Individual",
  OTHER: "Other",
};

export const CLIENT_STATUS_LABELS: Record<ClientStatus, string> = {
  PROSPECT: "Prospect",
  ONBOARDING: "Onboarding",
  ACTIVE: "Active",
  DORMANT: "Dormant",
  OFFBOARDED: "Offboarded",
};

export interface ClientGroup {
  id: string;
  name: string;
  primary_partner: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface CreateClientGroupPayload {
  name: string;
  notes?: string;
}

export interface ClientOrganization {
  id: string;
  group: string | null;
  group_name: string | null;
  name: string;
  entity_type: EntityType;
  pan: string;
  gstin: string;
  tan: string;
  cin: string;
  status: ClientStatus;
  email: string;
  phone: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface ClientOrganizationPayload {
  group?: string | null;
  name: string;
  entity_type: EntityType;
  pan?: string;
  gstin?: string;
  tan?: string;
  cin?: string;
  status: ClientStatus;
  email?: string;
  phone?: string;
  notes?: string;
}

export interface ClientContact {
  id: string;
  client_org: string;
  linked_user_id: string | null;
  full_name: string;
  email: string;
  phone: string;
  designation: string;
  is_primary: boolean;
  created_at: string;
}

export interface StaffClientAssignment {
  id: string;
  client_org: string;
  staff_user: string;
  staff_email: string;
  staff_name: string;
  assignment_role: string;
  is_active: boolean;
  created_at: string;
}

export interface CreateStaffAssignmentPayload {
  staff_user_id: string;
  assignment_role: string;
}
