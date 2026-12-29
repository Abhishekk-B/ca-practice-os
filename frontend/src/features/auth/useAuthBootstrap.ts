import { useEffect } from "react";

import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { RefreshResponse, UserMe } from "@/types/auth";

/**
 * Restores an in-memory access token on page reload using the HttpOnly refresh cookie.
 */
export function useAuthBootstrap(): void {
  const accessToken = useAuthStore((state) => state.accessToken);
  const setSession = useAuthStore((state) => state.setSession);
  const setAccessToken = useAuthStore((state) => state.setAccessToken);
  const clearSession = useAuthStore((state) => state.clearSession);

  useEffect(() => {
    let active = true;
    if (accessToken) {
      useAuthStore.getState().setBootstrapping(false);
      return;
    }

    (async () => {
      try {
        const refreshed = await apiRequest<RefreshResponse>("/auth/refresh/", {
          method: "POST",
          skipAuthRefresh: true,
        });
        if (!active) return;
        setAccessToken(refreshed.access);
        const me = await apiRequest<UserMe>("/auth/me/", { skipAuthRefresh: true });
        if (!active) return;
        setSession(refreshed.access, me, me.is_ca_staff && !me.mfa_enabled);
      } catch {
        if (!active) return;
        clearSession();
      }
    })();

    return () => {
      active = false;
    };
  }, [accessToken, clearSession, setAccessToken, setSession]);
}
