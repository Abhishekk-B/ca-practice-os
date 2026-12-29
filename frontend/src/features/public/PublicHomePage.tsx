import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, Mail, MapPin, Phone, Scale, ShieldCheck } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button, Card, FormField, LoadingSkeleton, StatusBadge } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { HealthResponse } from "@/types/auth";
import { ENTITY_TYPE_LABELS, type EntityType } from "@/types/clients";
import type {
  FirmProfile,
  PublicInquiryPayload,
  PublicInquiryResponse,
} from "@/types/public";

const DEFAULT_PRACTICE_AREAS = [
  "Statutory & Internal Audit",
  "GST Advisory & Reconciliation",
  "Direct Tax & TDS Compliance",
  "Company Law & ROC Filings",
];

export function PublicHomePage() {
  const [organizationName, setOrganizationName] = useState("");
  const [contactName, setContactName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [entityType, setEntityType] = useState<EntityType>("PVT_LTD");
  const [notes, setNotes] = useState("");
  const [submittedReceipt, setSubmittedReceipt] = useState<PublicInquiryResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const profileQuery = useQuery({
    queryKey: ["public-firm-profile"],
    queryFn: () => apiRequest<FirmProfile>("/public/firm-profile/", { skipAuthRefresh: true }),
  });

  const healthQuery = useQuery({
    queryKey: ["system-health"],
    queryFn: () => apiRequest<HealthResponse>("/health/", { skipAuthRefresh: true }),
  });

  const inquiryMutation = useMutation({
    mutationFn: (payload: PublicInquiryPayload) =>
      apiRequest<PublicInquiryResponse>("/public/inquiries/", {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuthRefresh: true,
      }),
    onSuccess: (data) => {
      setErrorMessage(null);
      setSubmittedReceipt(data);
      setOrganizationName("");
      setContactName("");
      setEmail("");
      setPhone("");
      setNotes("");
    },
    onError: (err) => {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.envelope.message);
      } else {
        setErrorMessage("Unable to submit inquiry at the moment.");
      }
    },
  });

  const handleInquirySubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmittedReceipt(null);
    inquiryMutation.mutate({
      organization_name: organizationName,
      contact_name: contactName,
      email,
      phone,
      entity_type: entityType,
      notes,
    });
  };

  const profile = profileQuery.data;
  const practiceAreas =
    profile && profile.practice_areas.length > 0
      ? profile.practice_areas
      : DEFAULT_PRACTICE_AREAS;

  return (
    <div className="mx-auto max-w-6xl space-y-14 px-6 py-12">
      {/* Firm Overview */}
      <section className="grid gap-8 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <StatusBadge label="Chartered Accountants • India" tone="info" />
          {profileQuery.isLoading ? (
            <div className="space-y-3">
              <LoadingSkeleton className="h-10 w-3/4" />
              <LoadingSkeleton className="h-6 w-full" />
              <LoadingSkeleton className="h-6 w-5/6" />
            </div>
          ) : (
            <>
              <h1 className="text-4xl font-bold tracking-tight text-slate-900">
                {profile?.firm_name ?? "CA PracticeOS"}
              </h1>
              <p className="text-lg font-medium text-brand-700">
                {profile?.tagline ?? "Chartered Accountants & Business Advisors"}
              </p>
              <p className="text-base leading-relaxed text-slate-600">
                {profile?.about_summary ??
                  "Providing statutory audit, taxation, GST reconciliation, and corporate compliance services with strict client confidentiality."}
              </p>
            </>
          )}

          <div className="flex flex-wrap items-center gap-4 text-sm text-slate-600">
            {profile?.icai_registration_no ? (
              <span className="inline-flex items-center gap-1.5">
                <Scale className="h-4 w-4 text-brand-600" />
                FRN: {profile.icai_registration_no}
              </span>
            ) : null}
            {profile?.office_cities && profile.office_cities.length > 0 ? (
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-4 w-4 text-brand-600" />
                {profile.office_cities.join(" • ")}
              </span>
            ) : null}
            {profile?.contact_email ? (
              <span className="inline-flex items-center gap-1.5">
                <Mail className="h-4 w-4 text-brand-600" />
                {profile.contact_email}
              </span>
            ) : null}
            {profile?.contact_phone ? (
              <span className="inline-flex items-center gap-1.5">
                <Phone className="h-4 w-4 text-brand-600" />
                {profile.contact_phone}
              </span>
            ) : null}
          </div>
        </div>

        <Card className="flex flex-col justify-between p-6">
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-brand-600" />
                <h2 className="text-sm font-semibold text-slate-900">Platform Status</h2>
              </div>
              {healthQuery.isLoading ? (
                <LoadingSkeleton className="h-5 w-20" />
              ) : healthQuery.isError ? (
                <StatusBadge label="API Offline" tone="warning" />
              ) : (
                <StatusBadge
                  label={`API ${healthQuery.data?.status.toUpperCase() ?? "OK"}`}
                  tone={healthQuery.data?.status === "ok" ? "success" : "danger"}
                />
              )}
            </div>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">
              Client documents and compliance records are isolated per organization, scanned before
              download, and protected with TOTP MFA for firm staff.
            </p>
          </div>
          <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            <span className="font-semibold text-slate-800">ICAI Notice: </span>
            {profile?.icai_disclaimer ??
              "This website is solely for informational purposes and does not constitute solicitation or advertisement."}
          </div>
        </Card>
      </section>

      {/* Practice Areas */}
      <section id="practice-areas" className="space-y-4">
        <h2 className="text-2xl font-semibold text-slate-900">Practice Areas</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {practiceAreas.map((area) => (
            <Card key={area} className="p-5">
              <h3 className="text-sm font-semibold text-slate-900">{area}</h3>
              <p className="mt-1.5 text-xs text-slate-500">
                Structured advisory and compliance execution tailored for Indian entities.
              </p>
            </Card>
          ))}
        </div>
      </section>

      {/* Consultation Inquiry Form */}
      <section id="consultation">
        <Card className="p-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-semibold text-slate-900">Request a Consultation</h2>
            <p className="mt-1 text-sm text-slate-600">
              Submit your organization details to initiate an informational onboarding inquiry.
            </p>
          </div>

          {submittedReceipt ? (
            <div className="mt-6 flex items-start gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <p className="font-medium">{submittedReceipt.message}</p>
                <p className="mt-1 text-xs">
                  Reference ID: <span className="font-mono">{submittedReceipt.id}</span> (
                  {submittedReceipt.status})
                </p>
              </div>
            </div>
          ) : null}

          {errorMessage ? (
            <div className="mt-6 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              {errorMessage}
            </div>
          ) : null}

          <form onSubmit={handleInquirySubmit} className="mt-6 grid gap-4 md:grid-cols-2">
            <FormField label="Organization / Entity Name" htmlFor="inq-org" required>
              <input
                id="inq-org"
                type="text"
                required
                value={organizationName}
                onChange={(e) => setOrganizationName(e.target.value)}
                placeholder="Acme Precision Pvt Ltd"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </FormField>

            <FormField label="Contact Person" htmlFor="inq-contact" required>
              <input
                id="inq-contact"
                type="text"
                required
                value={contactName}
                onChange={(e) => setContactName(e.target.value)}
                placeholder="Ananya Deshmukh"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </FormField>

            <FormField label="Business Email" htmlFor="inq-email" required>
              <input
                id="inq-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ananya@acmeprecision.in"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </FormField>

            <FormField label="Phone Number" htmlFor="inq-phone">
              <input
                id="inq-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 98200 00000"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </FormField>

            <FormField label="Entity Constitution" htmlFor="inq-entity" required>
              <select
                id="inq-entity"
                value={entityType}
                onChange={(e) => setEntityType(e.target.value as EntityType)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              >
                {Object.entries(ENTITY_TYPE_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Scope / Requirements" htmlFor="inq-notes">
                <textarea
                  id="inq-notes"
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Annual statutory audit, GST monthly reconciliation, or virtual CFO support..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
                />
              </FormField>
            </div>

            <div className="md:col-span-2">
              <Button type="submit" disabled={inquiryMutation.isPending}>
                {inquiryMutation.isPending ? "Submitting..." : "Submit Inquiry"}
              </Button>
            </div>
          </form>
        </Card>
      </section>
    </div>
  );
}
