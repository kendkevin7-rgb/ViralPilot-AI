import type { AdObjective, AdPlatform, AdStatus, OrgRole } from "@/types";

export const PLATFORM_LABELS: Record<AdPlatform, string> = {
  INSTAGRAM: "Instagram",
  FACEBOOK: "Facebook",
  TIKTOK: "TikTok",
  X: "X",
  LINKEDIN: "LinkedIn",
  WHATSAPP: "WhatsApp",
};

export const PLATFORMS = Object.keys(PLATFORM_LABELS) as AdPlatform[];

export const OBJECTIVE_LABELS: Record<AdObjective, string> = {
  AWARENESS: "Brand awareness",
  TRAFFIC: "Website traffic",
  ENGAGEMENT: "Engagement",
  LEADS: "Lead generation",
  SALES: "Sales",
  APP_PROMOTION: "App promotion",
};

export const OBJECTIVES = Object.keys(OBJECTIVE_LABELS) as AdObjective[];

export const AD_STATUS_LABELS: Record<AdStatus, string> = {
  DRAFT: "Draft",
  GENERATED: "Generated",
  APPROVED: "Approved",
  ARCHIVED: "Archived",
};

export const AD_STATUS_TONES: Record<
  AdStatus,
  "neutral" | "brand" | "success" | "warning"
> = {
  DRAFT: "neutral",
  GENERATED: "brand",
  APPROVED: "success",
  ARCHIVED: "warning",
};

const AD_EDITOR_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER", "CONTENT_CREATOR"];
const AD_MANAGER_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER"];
const AD_OWNER_ROLES: OrgRole[] = ["OWNER", "ADMIN"];

export function canEditAds(role: OrgRole | null | undefined): boolean {
  return Boolean(role && AD_EDITOR_ROLES.includes(role));
}

export function canApproveAds(role: OrgRole | null | undefined): boolean {
  return Boolean(role && AD_MANAGER_ROLES.includes(role));
}

export function canDeleteAds(role: OrgRole | null | undefined): boolean {
  return Boolean(role && AD_OWNER_ROLES.includes(role));
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
