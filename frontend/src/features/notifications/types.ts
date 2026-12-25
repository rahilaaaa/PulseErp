export type NotificationScope = "company" | "platform";

export interface AppNotification {
  id: number;
  event_type: string;
  module: string;
  title: string;
  body: string;
  link: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
  actor_name: string;
}

export interface NotificationPage {
  next: string | null;
  previous: string | null;
  results: AppNotification[];
}

export interface NotificationPreference {
  event_type: string;
  label: string;
  description: string;
  module: string;
  module_label?: string;
  mandatory: boolean;
  in_app: boolean;
  email: boolean;
}
