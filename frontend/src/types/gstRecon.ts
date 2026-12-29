export type ReconRunStatus = "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";

export type ReconMatchStatus =
  | "EXACT_MATCH"
  | "TOLERANCE_MATCH"
  | "VALUE_DATE_MISMATCH"
  | "MISSING_IN_PORTAL"
  | "MISSING_IN_BOOKS";

export const RECON_MATCH_LABELS: Record<ReconMatchStatus, string> = {
  EXACT_MATCH: "Exact Match",
  TOLERANCE_MATCH: "Matched with Tolerance",
  VALUE_DATE_MISMATCH: "Mismatched",
  MISSING_IN_PORTAL: "Missing in Portal",
  MISSING_IN_BOOKS: "Missing in Books",
};

export interface ReconRowData {
  supplier_gstin?: string;
  supplier_name?: string;
  invoice_no?: string;
  normalized_invoice_no?: string;
  invoice_date?: string;
  taxable_value?: string;
  cgst?: string;
  sgst?: string;
  igst?: string;
  total_tax?: string;
  grand_total?: string;
}

export interface ReconDiffField {
  books?: string;
  portal?: string;
  delta?: string;
}

export interface GSTReconItem {
  id: string;
  match_status: ReconMatchStatus;
  books_data_json: ReconRowData;
  portal_data_json: ReconRowData;
  diff_json: Record<string, ReconDiffField | string>;
  created_at: string;
}

export interface GSTReconSummary {
  total_books_rows?: number;
  total_portal_rows?: number;
  counts?: Record<ReconMatchStatus, number>;
  books_total_tax?: string;
  portal_total_tax?: string;
  tax_variance?: string;
}

export interface GSTReconRun {
  id: string;
  client_org: string;
  client_org_name: string;
  period: string;
  tolerance_amount: string;
  status: ReconRunStatus;
  summary_json: GSTReconSummary;
  error_message: string;
  items: GSTReconItem[];
  created_at: string;
  updated_at: string;
}
