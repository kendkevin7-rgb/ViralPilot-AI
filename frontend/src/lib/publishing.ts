import type { OrgRole, PublishingStatus, SocialAccountStatus } from "@/types";

export const SOCIAL_STATUS_LABELS: Record<SocialAccountStatus, string> = {
  CONNECTED: "Connected",
  NEEDS_REAUTH: "Needs reauthorization",
  DISCONNECTED: "Disconnected",
  ERROR: "Connection error",
};

export const SOCIAL_STATUS_TONES: Record<
  SocialAccountStatus,
  "success" | "warning" | "neutral" | "danger"
> = {
  CONNECTED: "success",
  NEEDS_REAUTH: "warning",
  DISCONNECTED: "neutral",
  ERROR: "danger",
};

export const PUBLISHING_STATUS_LABELS: Record<PublishingStatus, string> = {
  SCHEDULED: "Scheduled",
  PUBLISHING: "Publishing",
  PUBLISHED: "Published",
  FAILED: "Failed",
  CANCELLED: "Cancelled",
};

export const PUBLISHING_STATUS_TONES: Record<
  PublishingStatus,
  "brand" | "warning" | "success" | "danger" | "neutral"
> = {
  SCHEDULED: "brand",
  PUBLISHING: "warning",
  PUBLISHED: "success",
  FAILED: "danger",
  CANCELLED: "neutral",
};

const SOCIAL_MANAGER_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER"];
const SCHEDULER_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER", "CONTENT_CREATOR"];

export function canManageSocial(role: OrgRole | null | undefined): boolean {
  return Boolean(role && SOCIAL_MANAGER_ROLES.includes(role));
}

export function canSchedulePosts(role: OrgRole | null | undefined): boolean {
  return Boolean(role && SCHEDULER_ROLES.includes(role));
}

export function deviceTimezone(): string {
  if (typeof Intl === "undefined") return "UTC";
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMonthYear(date: Date): string {
  return date.toLocaleDateString(undefined, { month: "long", year: "numeric" });
}

export function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

export function parseServerDate(value: string): Date {
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;
  return new Date(normalized);
}

export function toLocalInputValue(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}
