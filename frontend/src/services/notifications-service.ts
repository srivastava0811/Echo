import { apiRequest } from "./api-client";
import type { NotificationListResponse, NotificationRecord } from "@/types/phase4";

export const notificationsService = {
  list: (params?: {
    unread_only?: boolean;
    notification_type?: string;
    monitor_id?: string;
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.unread_only) sp.set("unread_only", "true");
    if (params?.notification_type) sp.set("notification_type", params.notification_type);
    if (params?.monitor_id) sp.set("monitor_id", params.monitor_id);
    if (params?.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return apiRequest<NotificationListResponse>(`/notifications${qs ? `?${qs}` : ""}`);
  },
  unreadCount: () => apiRequest<{ unread_count: number }>("/notifications/unread-count"),
  markRead: (notificationId: string) =>
    apiRequest<NotificationRecord>(`/notifications/${encodeURIComponent(notificationId)}/read`, {
      method: "POST",
    }),
  markAllRead: () =>
    apiRequest<{ unread_count: number }>("/notifications/read-all", {
      method: "POST",
    }),
};
