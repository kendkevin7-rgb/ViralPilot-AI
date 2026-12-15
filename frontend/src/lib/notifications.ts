import type { NotificationType } from "@/types";

export const NOTIFICATION_LABELS: Record<NotificationType, string> = {
  PUBLISH_SUCCESS: "Publishing",
  PUBLISH_FAILED: "Publishing failure",
  UPCOMING_POST: "Upcoming post",
  ACCOUNT_DISCONNECTED: "Account disconnected",
  PERMISSION_EXPIRING: "Permission expiring",
  TREND_DISCOVERY: "Trend discovery",
  PERFORMANCE_MILESTONE: "Performance milestone",
  SUBSCRIPTION_EVENT: "Subscription",
};

export const NOTIFICATION_TONES: Record<
  NotificationType,
  "brand" | "success" | "warning" | "danger" | "neutral"
> = {
  PUBLISH_SUCCESS: "success",
  PUBLISH_FAILED: "danger",
  UPCOMING_POST: "brand",
  ACCOUNT_DISCONNECTED: "danger",
  PERMISSION_EXPIRING: "warning",
  TREND_DISCOVERY: "brand",
  PERFORMANCE_MILESTONE: "success",
  SUBSCRIPTION_EVENT: "neutral",
};
