import type { EntityType } from "@/types/clients";

export interface FirmProfile {
  id: string | null;
  firm_name: string;
  tagline: string;
  about_summary: string;
  icai_registration_no: string;
  icai_disclaimer: string;
  practice_areas: string[];
  office_cities: string[];
  contact_email: string;
  contact_phone: string;
}

export interface PublicInquiryPayload {
  organization_name: string;
  contact_name: string;
  email: string;
  phone?: string;
  entity_type: EntityType;
  notes?: string;
}

export interface PublicInquiryResponse {
  id: string;
  status: string;
  message: string;
}
