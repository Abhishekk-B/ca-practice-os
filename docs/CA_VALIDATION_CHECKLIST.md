# CA Validation Checklist

Generated from all `# TODO(CA-VALIDATION)` markers across the CA PracticeOS repository.
Before deploying to production, a practicing Chartered Accountant must review and sign off on each configurable statutory rule, taxonomy, numbering series, and ICAI compliance wording below.

---

## 1. Billing (`backend/apps/billing`)

- [ ] **Invoice Numbering Series, SAC Codes & GST Treatment**
  - **File:** [models.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/billing/models.py#L46-L47) (`FeeInvoice`)
  - **Action Required:** Confirm firm invoice numbering series, SAC codes, GST treatment (CGST/SGST vs IGST), and out-of-pocket reimbursement rules with CA.
- [ ] **Sequential FY Invoice Number Generator**
  - **File:** [services.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/billing/services.py#L46-L47) (`_generate_invoice_number`)
  - **Action Required:** Replace placeholder `INV-{fy}-{uuid}` with sequential firm FY numbering series validated by CA.

---

## 2. Compliance Engine (`backend/apps/compliance`)

- [ ] **Compliance Templates, Entity Applicability & Lead Times**
  - **File:** [models.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/compliance/models.py#L30-L31) (`ComplianceTemplate`)
  - **Action Required:** Configure and validate all compliance templates, applicable entity types, due days, and reminder lead times by a practicing CA (no statutory due dates are hardcoded).
- [ ] **Period-Offset Calculation Rules**
  - **File:** [services.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/compliance/services.py#L41) (`_compute_next_period`)
  - **Action Required:** Confirm period-offset rules (e.g., filing in `M+1` vs `M`) with CA.

---

## 3. Document Vault (`backend/apps/documents`)

- [ ] **FY Folder Taxonomy & Statutory Retention Periods**
  - **File:** [models.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/documents/models.py#L12) (`DocumentCategory`)
  - **Action Required:** Confirm FY folder taxonomy and statutory document retention periods with a practicing CA.

---

## 4. GST Reconciliation Engine (`backend/apps/gst_recon`)

- [ ] **Rounding Tolerance, FY Prefix Stripping, Credit/Debit Notes & RCM Rules**
  - **File:** [models.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/gst_recon/models.py#L30-L31) (`GSTReconRun`)
  - **Action Required:** Confirm default rupee rounding tolerance, FY prefix stripping patterns, credit/debit note handling, and Reverse Charge Mechanism (RCM) rules with a practicing CA.
- [ ] **Invoice Number Normalization & FY Prefix Patterns**
  - **File:** [parsers.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/gst_recon/parsers.py#L11-L13) (`DEFAULT_FY_PREFIX_RE`)
  - **Action Required:** Confirm configurable FY prefix patterns and invoice normalization rules (e.g., credit notes vs tax invoices) with a practicing CA.

---

## 5. Public Website & ICAI Compliance (`backend/apps/public_site`)

- [ ] **Firm Profile Copy, Practice Areas & ICAI Disclaimer**
  - **File:** [models.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/public_site/models.py#L10-L11) (`FirmProfile`)
  - **Action Required:** Verify firm name, practice area wording, and ICAI disclaimer against current ICAI Website Guidelines (push vs pull model; no solicitation or advertisement).
- [ ] **Default FirmProfile Seeding**
  - **File:** [selectors.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/public_site/selectors.py#L24) (`get_published_firm_profile`)
  - **Action Required:** Seed `FirmProfile` via Django Admin with ICAI-approved copy and disclaimer.
- [ ] **Lead-Capture Consent & Inquiry Disclaimer**
  - **File:** [services.py](file:///c:/Users/Abhishek/Desktop/Portfolio/ca-practice-os/backend/apps/public_site/services.py#L17) (`submit_public_inquiry`)
  - **Action Required:** Verify lead-capture consent and disclaimer wording per ICAI rules.
