export type UserRole =
  | "MANAGING_PARTNER"
  | "PARTNER"
  | "MANAGER"
  | "ARTICLE_ASSISTANT"
  | "BILLING_ADMIN"
  | "CLIENT_ADMIN"
  | "CLIENT_ACCOUNTANT";

export interface UserMe {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  is_ca_staff: boolean;
  is_client_user: boolean;
  mfa_enabled: boolean;
  mfa_required: boolean;
  created_at: string;
}

export interface ApiErrorEnvelope {
  code: string;
  message: string;
  field_errors: Record<string, string[] | string>;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface LoginSuccessResponse {
  mfa_required: false;
  mfa_setup_required: boolean;
  access: string;
  user: UserMe;
}

export interface LoginMFAChallengeResponse {
  mfa_required: true;
  mfa_setup_required: false;
  challenge_token: string;
}

export type LoginResponse = LoginSuccessResponse | LoginMFAChallengeResponse;

export interface MFALoginVerifyPayload {
  challenge_token: string;
  code: string;
}

export interface RefreshResponse {
  access: string;
}

export interface TOTPSetupResponse {
  secret: string;
  provisioning_uri: string;
}

export interface TOTPConfirmPayload {
  code: string;
}

export interface TOTPStatusResponse {
  mfa_enabled: boolean;
  user: UserMe;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  checks: {
    database: "ok" | "error";
  };
}
