export type ServiceCategory =
  | "GST"
  | "INCOME_TAX"
  | "AUDIT"
  | "ROC_MCA"
  | "ACCOUNTING"
  | "ADVISORY"
  | "OTHER";

export type ServiceFrequency = "MONTHLY" | "QUARTERLY" | "ANNUAL" | "ONE_TIME";

export type FeeType = "RETAINER" | "MILESTONE" | "FIXED" | "HOURLY";

export const SERVICE_CATEGORY_LABELS: Record<ServiceCategory, string> = {
  GST: "GST Compliance & Advisory",
  INCOME_TAX: "Income Tax & TDS",
  AUDIT: "Audit & Assurance",
  ROC_MCA: "ROC / MCA Secretarial",
  ACCOUNTING: "Bookkeeping & MIS",
  ADVISORY: "Advisory & Virtual CFO",
  OTHER: "Other",
};

export interface ServiceCatalogItem {
  id: string;
  name: string;
  category: ServiceCategory;
  frequency: ServiceFrequency;
  default_fee_type: FeeType;
  default_checklist_json: string[];
  description: string;
  is_active: boolean;
  created_at: string;
}

export interface CreateServiceCatalogPayload {
  name: string;
  category: ServiceCategory;
  frequency: ServiceFrequency;
  default_fee_type: FeeType;
  default_checklist_json: string[];
  description?: string;
  is_active?: boolean;
}

export interface ClientServiceSubscription {
  id: string;
  client_org: string;
  client_org_name: string;
  service: string;
  service_name: string;
  start_date: string;
  is_active: boolean;
  created_at: string;
}

export interface SubscribeClientServicePayload {
  service_id: string;
  start_date?: string | null;
}

export interface OnboardingChecklistItem {
  id: string;
  client_org: string;
  subscription: string | null;
  title: string;
  is_completed: boolean;
  completed_by: string | null;
  completed_by_email: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ToggleChecklistPayload {
  is_completed: boolean;
}
