export type NotificationChannel = "IN_APP" | "EMAIL" | "WHATSAPP";
export type NotificationStatus = "PENDING" | "SENT" | "FAILED";

export interface NotificationItem {
  id: string;
  channel: NotificationChannel;
  template_key: string;
  title: string;
  body: string;
  is_read: boolean;
  read_at: string | null;
  status: NotificationStatus;
  sent_at: string | null;
  payload_json: Record<string, string>;
  created_at: string;
}
