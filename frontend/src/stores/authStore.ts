import { create } from "zustand";

import type { UserMe } from "@/types/auth";
import type { ClientStatus, EntityType } from "@/types/clients";

interface AuthUIState {
  accessToken: string | null;
  user: UserMe | null;
  mfaSetupRequired: boolean;
  isBootstrapping: boolean;
  sidebarOpen: boolean;
  clientSearch: string;
  clientStatusFilter: ClientStatus | "ALL";
  clientEntityFilter: EntityType | "ALL";
  setSession: (accessToken: string, user: UserMe, mfaSetupRequired?: boolean) => void;
  setAccessToken: (accessToken: string) => void;
  setUser: (user: UserMe) => void;
  setBootstrapping: (isBootstrapping: boolean) => void;
  clearSession: () => void;
  toggleSidebar: () => void;
  setClientSearch: (search: string) => void;
  setClientStatusFilter: (status: ClientStatus | "ALL") => void;
  setClientEntityFilter: (entityType: EntityType | "ALL") => void;
}

/**
 * Stores ephemeral auth metadata and client UI state in memory only.
 * Refresh tokens remain exclusively in HttpOnly cookies managed by the backend.
 */
export const useAuthStore = create<AuthUIState>((set) => ({
  accessToken: null,
  user: null,
  mfaSetupRequired: false,
  isBootstrapping: true,
  sidebarOpen: true,
  clientSearch: "",
  clientStatusFilter: "ALL",
  clientEntityFilter: "ALL",
  setSession: (accessToken, user, mfaSetupRequired = false) =>
    set({ accessToken, user, mfaSetupRequired, isBootstrapping: false }),
  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) =>
    set({ user, mfaSetupRequired: user.is_ca_staff && !user.mfa_enabled }),
  setBootstrapping: (isBootstrapping) => set({ isBootstrapping }),
  clearSession: () =>
    set({
      accessToken: null,
      user: null,
      mfaSetupRequired: false,
      isBootstrapping: false,
    }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  setClientSearch: (clientSearch) => set({ clientSearch }),
  setClientStatusFilter: (clientStatusFilter) => set({ clientStatusFilter }),
  setClientEntityFilter: (clientEntityFilter) => set({ clientEntityFilter }),
}));
