import type { EntityType } from "@/types/clients";

export type ComplianceFrequency = "MONTHLY" | "QUARTERLY" | "ANNUAL" | "ONE_TIME";

export type ComplianceEventStatus =
  | "UPCOMING"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "OVERDUE"
  | "WAIVED";

export const COMPLIANCE_STATUS_LABELS: Record<ComplianceEventStatus, string> = {
  UPCOMING: "Upcoming",
  IN_PROGRESS: "In Progress",
  COMPLETED: "Completed",
  OVERDUE: "Overdue",
  WAIVED: "Waived",
};

export interface ComplianceTemplate {
  id: string;
  name: string;
  service: string;
  service_name: string;
  applicable_entity_types: EntityType[];
  frequency: ComplianceFrequency;
  default_due_day: number;
  lead_time_days: number;
  is_active: boolean;
  created_at: string;
}

export interface ComplianceEvent {
  id: string;
  client_org: string;
  client_org_name: string;
  template: string;
  template_name: string;
  fy: string;
  period_key: string;
  due_date: string;
  override_date: string | null;
  override_reason: string;
  effective_due_date: string;
  status: ComplianceEventStatus;
  created_at: string;
}

export interface OverrideComplianceDatePayload {
  override_date: string;
  override_reason: string;
}
