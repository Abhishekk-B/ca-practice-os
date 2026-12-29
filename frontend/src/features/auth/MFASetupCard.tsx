import { useMutation } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Card, StatusBadge } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { TOTPConfirmPayload, TOTPSetupResponse, TOTPStatusResponse } from "@/types/auth";

export function MFASetupCard() {
  const user = useAuthStore((state) => state.user);
  const setUser = useAuthStore((state) => state.setUser);

  const [setupData, setSetupData] = useState<TOTPSetupResponse | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);

  const setupMutation = useMutation({
    mutationFn: () => apiRequest<TOTPSetupResponse>("/auth/mfa/setup/", { method: "POST" }),
    onSuccess: (data) => {
      setError(null);
      setSetupData(data);
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.envelope.message : "Failed to initiate MFA.");
    },
  });

  const confirmMutation = useMutation({
    mutationFn: (payload: TOTPConfirmPayload) =>
      apiRequest<TOTPStatusResponse>("/auth/mfa/confirm/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (data) => {
      setError(null);
      setSetupData(null);
      setCode("");
      setUser(data.user);
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.envelope.message : "Invalid code.");
    },
  });

  const handleConfirm = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    confirmMutation.mutate({ code });
  };

  if (!user) return null;

  return (
    <Card className="p-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="h-5 w-5 text-brand-600" />
          <h2 className="text-base font-semibold text-slate-900">TOTP Multi-Factor Authentication</h2>
        </div>
        <StatusBadge
          label={user.mfa_enabled ? "Enabled" : "Not Enabled"}
          tone={user.mfa_enabled ? "success" : "warning"}
        />
      </div>

      {error ? (
        <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>
      ) : null}

      {!user.mfa_enabled && !setupData ? (
        <div className="mt-4">
          <p className="text-sm text-slate-600">
            {user.is_ca_staff
              ? "CA firm security policy requires TOTP MFA on all staff accounts."
              : "Protect your client portal account with an authenticator app."}
          </p>
          <button
            type="button"
            onClick={() => setupMutation.mutate()}
            disabled={setupMutation.isPending}
            className="mt-4 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            {setupMutation.isPending ? "Generating Secret..." : "Configure Authenticator"}
          </button>
        </div>
      ) : null}

      {setupData ? (
        <form onSubmit={handleConfirm} className="mt-4 space-y-3">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <p className="font-medium">Secret Key: {setupData.secret}</p>
            <p className="mt-1 break-all text-slate-500">URI: {setupData.provisioning_uri}</p>
          </div>
          <div className="flex gap-3">
            <input
              type="text"
              inputMode="numeric"
              placeholder="Enter 6-digit code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              required
              className="w-48 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={confirmMutation.isPending}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              {confirmMutation.isPending ? "Confirming..." : "Confirm MFA"}
            </button>
          </div>
        </form>
      ) : null}
    </Card>
  );
}
