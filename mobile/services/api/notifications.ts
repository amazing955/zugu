import { apiClient } from "./client";

export interface ZuguNotification {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  priority: "LOW" | "NORMAL" | "HIGH" | "CRITICAL";
  related_trip_id: string | null;
  data: Record<string, unknown>;
  is_read: boolean;
  read_at: string | null;
  is_archived: boolean;
  created_at: string;
}

interface NotificationListResponse {
  success: boolean;
  message: string;
  data: ZuguNotification[];
  pagination: {
    count: number;
    page: number;
    pages: number;
    next: string | null;
    previous: string | null;
  };
}

interface UnreadCountResponse {
  success: boolean;
  message: string;
  data: { unread_count: number };
}

export async function getNotifications() {
  const response = await apiClient.get<NotificationListResponse>("/notifications/");
  return response.data.data;
}

export async function getUnreadNotificationCount() {
  const response = await apiClient.get<UnreadCountResponse>("/notifications/unread-count/");
  return response.data.data.unread_count;
}

export async function markNotificationRead(id: number) {
  await apiClient.patch(`/notifications/${id}/read/`);
}

export async function markAllNotificationsRead() {
  await apiClient.post("/notifications/read-all/");
}
