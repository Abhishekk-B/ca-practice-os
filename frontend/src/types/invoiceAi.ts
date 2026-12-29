export type ExtractionStatus =
  | "PROCESSING"
  | "READY"
  | "NEEDS_REVIEW"
  | "VERIFIED"
  | "FAILED";

export interface ExtractedLineItem {
  description: string;
  hsn_sac: string;
  taxable_value: string;
  tax_amount: string;
}

export interface ExtractedInvoice {
  id: string;
  client_org: string;
  client_org_name: string;
  document_version: string;
  document_id: string;
  original_filename: string;
  status: ExtractionStatus;
  vendor_name: string;
  vendor_gstin: string;
  invoice_no: string;
  invoice_date: string | null;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  grand_total: string;
  line_items_json: ExtractedLineItem[];
  confidence_json: Record<string, number>;
  validation_errors_json: string[];
  is_verified: boolean;
  verified_by: string | null;
  verified_by_email: string | null;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExtractInvoicePayload {
  document_version_id: string;
}

export interface VerifyExtractedInvoicePayload {
  vendor_name: string;
  vendor_gstin: string;
  invoice_no: string;
  invoice_date: string | null;
  taxable_value: string;
  cgst: string;
  sgst: string;
  igst: string;
  grand_total: string;
}
