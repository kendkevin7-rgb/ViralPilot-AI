import type { OrgRole, PlanTier, TrendCategory, TrendDirection } from "@/types";

export const TREND_CATEGORY_LABELS: Record<TrendCategory, string> = {
  HASHTAG: "Hashtag",
  TOPIC: "Topic",
  PRODUCT: "Product",
  FORMAT: "Content format",
};

export const TREND_CATEGORIES = Object.keys(TREND_CATEGORY_LABELS) as TrendCategory[];

export const TREND_DIRECTION_LABELS: Record<TrendDirection, string> = {
  RISING: "Rising",
  STEADY: "Steady",
  COOLING: "Cooling",
};

export const TREND_DIRECTIONS = Object.keys(TREND_DIRECTION_LABELS) as TrendDirection[];

export const TREND_DIRECTION_TONES: Record<
  TrendDirection,
  "success" | "brand" | "neutral"
> = {
  RISING: "success",
  STEADY: "brand",
  COOLING: "neutral",
};

const TREND_MANAGER_ROLES: OrgRole[] = ["OWNER", "ADMIN", "MARKETING_MANAGER"];
const TREND_PLANS: PlanTier[] = ["PROFESSIONAL", "BUSINESS", "AGENCY"];

export function canRefreshTrends(role: OrgRole | null | undefined): boolean {
  return Boolean(role && TREND_MANAGER_ROLES.includes(role));
}

export function trendIntelligenceIncluded(plan: PlanTier | null | undefined): boolean {
  return Boolean(plan && TREND_PLANS.includes(plan));
}

export function formatScore(value: number): string {
  return value.toFixed(1);
}

export function formatConfidence(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function formatGrowth(value: number): string {
  return `${value >= 0 ? "+" : ""}${value.toFixed(1)}%`;
}

export function searchInterestLabel(value: number | null): string {
  return value === null ? "Unavailable" : value.toFixed(1);
}

export function formatTrendTimestamp(value: string | null | undefined): string {
  if (!value) return "—";
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;
  return new Date(normalized).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
