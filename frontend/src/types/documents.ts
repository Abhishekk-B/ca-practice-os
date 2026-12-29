export type DocumentCategory =
  | "KYC"
  | "GST"
  | "INCOME_TAX"
  | "AUDIT"
  | "ROC_MCA"
  | "FINANCIALS"
  | "AGREEMENT"
  | "OTHER";

export type DocumentStatus = "ACTIVE" | "ARCHIVED";

export type ScanStatus = "PENDING" | "SCANNING" | "SAFE" | "INFECTED" | "FAILED";

export const DOCUMENT_CATEGORY_LABELS: Record<DocumentCategory, string> = {
  KYC: "KYC & Registrations",
  GST: "GST Returns & Invoices",
  INCOME_TAX: "Income Tax & TDS",
  AUDIT: "Audit & Assurance",
  ROC_MCA: "ROC / MCA Filings",
  FINANCIALS: "Financial Statements",
  AGREEMENT: "Agreements & Deeds",
  OTHER: "Other",
};

export interface DocumentVersion {
  id: string;
  version_no: number;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  scan_status: ScanStatus;
  scanned_at: string | null;
  upload_confirmed_at: string | null;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  client_org: string;
  client_org_name: string;
  fy: string;
  category: DocumentCategory;
  title: string;
  status: DocumentStatus;
  versions: DocumentVersion[];
  created_at: string;
  updated_at: string;
}

export interface UploadUrlRequestPayload {
  fy: string;
  category: DocumentCategory;
  title: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash?: string;
  document_id?: string | null;
}

export interface UploadUrlResponse {
  document_id: string;
  version: DocumentVersion;
  upload_url: string;
  expires_in: number;
}

export interface ConfirmUploadPayload {
  version_id: string;
  sha256_hash?: string;
}

export interface ConfirmUploadResponse {
  document_id: string;
  version: DocumentVersion;
}

export interface DownloadUrlResponse {
  document_id: string;
  version_id: string;
  download_url: string;
  expires_in: number;
}
