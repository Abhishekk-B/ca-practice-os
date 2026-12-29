import type { FeeInvoiceItem } from "@/types/billing";
import type { ClientStatus, EntityType } from "@/types/clients";
import type { ComplianceEvent } from "@/types/compliance";
import type { ClientServiceSubscription } from "@/types/services";
import type { ExternalTaskStatus } from "@/types/tasks";

export interface PortalOrganizationSummary {
  id: string;
  name: string;
  entity_type: EntityType;
  status: ClientStatus;
}

export interface PortalTaskSummary {
  id: string;
  client_org: string;
  client_org_name: string;
  title: string;
  external_status: ExternalTaskStatus;
  due_date: string | null;
  created_at: string;
}

export interface PortalDashboardSummary {
  organizations: PortalOrganizationSummary[];
  active_services_count: number;
  active_services: ClientServiceSubscription[];
  pending_document_requests_count: number;
  pending_document_requests: PortalTaskSummary[];
  pending_uploads_count: number;
  upcoming_compliance_count: number;
  upcoming_compliance: ComplianceEvent[];
  tasks: PortalTaskSummary[];
  billing_accessible: boolean;
  unpaid_invoices_count: number;
  unpaid_total: string;
  unpaid_invoices: FeeInvoiceItem[];
}
