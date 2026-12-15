import type { OrgRole, PlanTier } from "@/types";

const PLAN_ORDER: PlanTier[] = ["FREE", "STARTER", "PROFESSIONAL", "BUSINESS", "AGENCY"];

export function planAtLeast(plan: PlanTier | null | undefined, minimum: PlanTier): boolean {
  if (!plan) return false;
  return PLAN_ORDER.indexOf(plan) >= PLAN_ORDER.indexOf(minimum);
}

export function advancedAnalyticsIncluded(plan: PlanTier | null | undefined): boolean {
  return planAtLeast(plan, "PROFESSIONAL");
}

export function reportExportIncluded(plan: PlanTier | null | undefined): boolean {
  return planAtLeast(plan, "BUSINESS");
}

export function aiAssistantIncluded(plan: PlanTier | null | undefined): boolean {
  return planAtLeast(plan, "PROFESSIONAL");
}

export const MANAGER_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER"];

export function canManageMarketing(role: OrgRole | null | undefined): boolean {
  return Boolean(role && MANAGER_ROLES.includes(role));
}

export function canManageBilling(role: OrgRole | null | undefined): boolean {
  return role === "OWNER";
}
