export type BillingType = "RETAINER" | "MILESTONE";

export type InvoiceStatus =
  | "DRAFT"
  | "SENT"
  | "PARTIALLY_PAID"
  | "PAID"
  | "OVERDUE"
  | "VOID";

export type PaymentMode =
  | "UPI"
  | "NEFT_RTGS"
  | "IMPS"
  | "CHEQUE"
  | "RAZORPAY"
  | "CASH"
  | "OTHER";

export const INVOICE_STATUS_LABELS: Record<InvoiceStatus, string> = {
  DRAFT: "Draft",
  SENT: "Sent",
  PARTIALLY_PAID: "Partially Paid",
  PAID: "Paid",
  OVERDUE: "Overdue",
  VOID: "Void",
};

export const PAYMENT_MODE_LABELS: Record<PaymentMode, string> = {
  UPI: "UPI",
  NEFT_RTGS: "NEFT / RTGS",
  IMPS: "IMPS",
  CHEQUE: "Cheque",
  RAZORPAY: "Razorpay",
  CASH: "Cash",
  OTHER: "Other",
};

export interface InvoiceLineItem {
  description: string;
  amount: string;
}

export interface PaymentRecordItem {
  id: string;
  invoice: string;
  amount_received: string;
  tds_deducted: string;
  payment_mode: PaymentMode;
  reference_no: string;
  paid_at: string;
  recorded_by: string | null;
  recorded_by_email: string | null;
  notes: string;
  created_at: string;
}

export interface FeeInvoiceItem {
  id: string;
  client_org: string;
  client_org_name: string;
  invoice_no: string;
  billing_type: BillingType;
  fy: string;
  issue_date: string;
  due_date: string;
  subtotal: string;
  tax_amount: string;
  total_amount: string;
  amount_settled: string;
  balance_due: string;
  status: InvoiceStatus;
  sac_code: string;
  line_items_json: InvoiceLineItem[];
  sent_at: string | null;
  payments: PaymentRecordItem[];
  created_at: string;
  updated_at: string;
}

export interface CreateFeeInvoicePayload {
  client_org: string;
  invoice_no?: string;
  billing_type: BillingType;
  fy: string;
  issue_date: string;
  due_date: string;
  subtotal: string;
  tax_amount: string;
  sac_code?: string;
  line_items_json: InvoiceLineItem[];
}

export interface RecordPaymentPayload {
  amount_received: string;
  tds_deducted: string;
  payment_mode: PaymentMode;
  reference_no?: string;
  notes?: string;
}

export interface RecordPaymentResponse {
  payment: PaymentRecordItem;
  invoice: FeeInvoiceItem;
}

export interface ReceivablesAgingSummary {
  current: string;
  days_1_30: string;
  days_31_60: string;
  days_61_90: string;
  days_90_plus: string;
  total_outstanding: string;
}
