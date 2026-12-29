import { useMutation } from "@tanstack/react-query";
import { KeyRound, ShieldAlert } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";

import { Card } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type {
  LoginPayload,
  LoginResponse,
  MFALoginVerifyPayload,
  LoginSuccessResponse,
} from "@/types/auth";

export function LoginPage() {
  const navigate = useNavigate();
  const setSession = useAuthStore((state) => state.setSession);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const routeAfterLogin = (result: LoginSuccessResponse) => {
    setSession(result.access, result.user, result.mfa_setup_required);
    if (result.user.is_ca_staff) {
      navigate("/dashboard", { replace: true });
    } else {
      navigate("/portal", { replace: true });
    }
  };

  const loginMutation = useMutation({
    mutationFn: (payload: LoginPayload) =>
      apiRequest<LoginResponse>("/auth/login/", {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuthRefresh: true,
      }),
    onSuccess: (data) => {
      setErrorMessage(null);
      if (data.mfa_required) {
        setChallengeToken(data.challenge_token);
        return;
      }
      routeAfterLogin(data);
    },
    onError: (err) => {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.envelope.message);
      } else {
        setErrorMessage("Unable to reach authentication service.");
      }
    },
  });

  const mfaMutation = useMutation({
    mutationFn: (payload: MFALoginVerifyPayload) =>
      apiRequest<LoginSuccessResponse>("/auth/mfa/login-verify/", {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuthRefresh: true,
      }),
    onSuccess: (data) => {
      setErrorMessage(null);
      routeAfterLogin(data);
    },
    onError: (err) => {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.envelope.message);
      } else {
        setErrorMessage("MFA verification failed.");
      }
    },
  });

  const handleCredentialsSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    loginMutation.mutate({ email, password });
  };

  const handleMfaSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!challengeToken) return;
    mfaMutation.mutate({ challenge_token: challengeToken, code: totpCode });
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <Card className="w-full max-w-md p-8">
        <div className="mb-6 flex items-center gap-2.5">
          <KeyRound className="h-6 w-6 text-brand-600" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Sign in to CA PracticeOS</h1>
            <p className="text-xs text-slate-500">
              {challengeToken ? "Enter your 6-digit authenticator code" : "CA Staff & Client Portal"}
            </p>
          </div>
        </div>

        {errorMessage ? (
          <div className="mb-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        ) : null}

        {challengeToken ? (
          <form onSubmit={handleMfaSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="totp-code">
                Authenticator Code
              </label>
              <input
                id="totp-code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="123456"
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={mfaMutation.isPending}
              className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {mfaMutation.isPending ? "Verifying..." : "Verify & Sign In"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleCredentialsSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="email">
                Work Email
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="partner@firm.in"
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={loginMutation.isPending}
              className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {loginMutation.isPending ? "Signing in..." : "Sign In"}
            </button>
          </form>
        )}
      </Card>
    </div>
  );
}
