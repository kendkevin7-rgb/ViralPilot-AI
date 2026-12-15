import type {
  AnalyticsTotals,
  BestTimeBasis,
  MetricKind,
  PlatformBreakdown,
} from "@/types";

export const METRIC_LABELS: Record<MetricKind, string> = {
  REACH: "Reach",
  IMPRESSIONS: "Impressions",
  VIEWS: "Views",
  LIKES: "Likes",
  COMMENTS: "Comments",
  SHARES: "Shares",
  SAVES: "Saves",
  CLICKS: "Clicks",
  CONVERSIONS: "Conversions",
};

export const DAY_LABELS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export const BEST_TIME_BASIS_LABELS: Record<BestTimeBasis, string> = {
  historical_performance: "Your published post performance",
  audience_activity: "Audience activity data",
  rule_of_thumb: "General best-practice estimate",
};

export function formatCompactNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat(undefined, {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${value.toFixed(1)}%`;
}

export function formatDelta(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const prefix = value > 0 ? "+" : "";
  return `${prefix}${value.toFixed(1)}%`;
}

export function deltaTone(value: number | null | undefined): "success" | "danger" | "neutral" {
  if (value === null || value === undefined || value === 0) return "neutral";
  return value > 0 ? "success" : "danger";
}

export function formatHour(hour: number): string {
  const normalized = hour % 24;
  const suffix = normalized < 12 ? "AM" : "PM";
  const display = normalized % 12 === 0 ? 12 : normalized % 12;
  return `${display} ${suffix}`;
}

export function platformEngagements(platform: PlatformBreakdown): number | null {
  return platform.totals.engagements;
}

export function totalsEntries(totals: AnalyticsTotals): Array<[MetricKind, number | null]> {
  const mapping: Array<[MetricKind, number | null]> = [
    ["REACH", totals.reach],
    ["IMPRESSIONS", totals.impressions],
    ["VIEWS", totals.views],
    ["LIKES", totals.likes],
    ["COMMENTS", totals.comments],
    ["SHARES", totals.shares],
    ["SAVES", totals.saves],
    ["CLICKS", totals.clicks],
    ["CONVERSIONS", totals.conversions],
  ];
  return mapping;
}
