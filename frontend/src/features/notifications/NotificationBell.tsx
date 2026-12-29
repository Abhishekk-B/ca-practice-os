import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check } from "lucide-react";
import { useState } from "react";

import { apiRequest } from "@/lib/api";
import type { PaginatedResponse } from "@/types/common";
import type { NotificationItem } from "@/types/notifications";

export function NotificationBell() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);

  const notificationsQuery = useQuery({
    queryKey: ["notifications", "in-app"],
    queryFn: () =>
      apiRequest<PaginatedResponse<NotificationItem>>("/notifications/?channel=IN_APP&page_size=20"),
    refetchInterval: 30_000,
  });

  const markReadMutation = useMutation({
    mutationFn: (notificationId: string) =>
      apiRequest<NotificationItem>(`/notifications/${notificationId}/mark-read/`, {
        method: "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications", "in-app"] });
    },
  });

  const items = notificationsQuery.data?.results ?? [];
  const unreadCount = items.filter((n) => !n.is_read).length;

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        aria-label="Open notifications"
      >
        <Bell className="h-5 w-5" />
        {unreadCount > 0 ? (
          <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
            {unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <>
          <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} aria-hidden="true" />
          <div className="absolute right-0 z-40 mt-2 w-80 rounded-xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <span className="text-sm font-semibold text-slate-900">Notifications</span>
              <span className="text-xs text-slate-500">{unreadCount} unread</span>
            </div>

            <div className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
              {notificationsQuery.isLoading ? (
                <p className="p-4 text-xs text-slate-500">Loading notifications...</p>
              ) : items.length === 0 ? (
                <p className="p-4 text-xs text-slate-500">No notifications yet.</p>
              ) : (
                items.map((item) => (
                  <div
                    key={item.id}
                    className={`p-3.5 text-xs ${item.is_read ? "bg-white" : "bg-brand-50/50"}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-semibold text-slate-900">{item.title}</p>
                      {!item.is_read ? (
                        <button
                          type="button"
                          onClick={() => markReadMutation.mutate(item.id)}
                          disabled={markReadMutation.isPending}
                          className="inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-brand-700 hover:bg-brand-100"
                          title="Mark as Read"
                        >
                          <Check className="h-3 w-3" />
                          Read
                        </button>
                      ) : null}
                    </div>
                    <p className="mt-1 text-slate-600">{item.body}</p>
                    <p className="mt-1.5 text-[11px] text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
