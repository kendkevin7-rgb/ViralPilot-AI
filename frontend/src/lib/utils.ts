import type { OrgRole, PlanTier } from "@/types";

export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}

export const ROLE_LABELS: Record<OrgRole, string> = {
  OWNER: "Owner",
  ADMIN: "Administrator",
  MARKETING_MANAGER: "Marketing Manager",
  CONTENT_CREATOR: "Content Creator",
  ANALYST: "Analyst",
};

export const PLAN_LABELS: Record<PlanTier, string> = {
  FREE: "Free",
  STARTER: "Starter",
  PROFESSIONAL: "Professional",
  BUSINESS: "Business",
  AGENCY: "Agency",
};

export const MANAGEABLE_ROLES: OrgRole[] = [
  "ADMIN",
  "MARKETING_MANAGER",
  "CONTENT_CREATOR",
  "ANALYST",
];

export const INDUSTRIES = [
  "Retail & E-commerce",
  "Food & Beverage",
  "Fashion & Beauty",
  "Technology & SaaS",
  "Health & Wellness",
  "Travel & Hospitality",
  "Education",
  "Real Estate",
  "Professional Services",
  "Media & Entertainment",
  "Nonprofit",
  "Other",
];

export const COUNTRIES: Array<{ code: string; name: string }> = [
  { code: "RW", name: "Rwanda" },
  { code: "KE", name: "Kenya" },
  { code: "UG", name: "Uganda" },
  { code: "TZ", name: "Tanzania" },
  { code: "BI", name: "Burundi" },
  { code: "NG", name: "Nigeria" },
  { code: "ZA", name: "South Africa" },
  { code: "GH", name: "Ghana" },
  { code: "ET", name: "Ethiopia" },
  { code: "US", name: "United States" },
  { code: "GB", name: "United Kingdom" },
  { code: "CA", name: "Canada" },
  { code: "IN", name: "India" },
  { code: "AE", name: "United Arab Emirates" },
];

export const TIMEZONES = [
  "Africa/Kigali",
  "Africa/Nairobi",
  "Africa/Kampala",
  "Africa/Dar_es_Salaam",
  "Africa/Lagos",
  "Africa/Johannesburg",
  "Africa/Accra",
  "Africa/Addis_Ababa",
  "Europe/London",
  "Europe/Paris",
  "America/New_York",
  "Asia/Dubai",
  "UTC",
];

export const BRAND_TONES: Array<{ value: string; label: string }> = [
  { value: "professional", label: "Professional" },
  { value: "conversational", label: "Conversational" },
  { value: "promotional", label: "Promotional" },
  { value: "educational", label: "Educational" },
  { value: "entertaining", label: "Entertaining" },
  { value: "storytelling", label: "Storytelling" },
];

export function countryName(code: string): string {
  return COUNTRIES.find((country) => country.code === code)?.name ?? code;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function humanizeAction(action: string): string {
  return action
    .split(".")
    .map((part) => part.replace(/_/g, " "))
    .join(" · ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

export const PLAN_LIMITS: Record<PlanTier, { business_profiles: number; team_members: number; social_accounts: number; ai_generations_per_month: number }> = {
  FREE: { business_profiles: 1, team_members: 3, social_accounts: 1, ai_generations_per_month: 30 },
  STARTER: { business_profiles: 2, team_members: 5, social_accounts: 3, ai_generations_per_month: 150 },
  PROFESSIONAL: { business_profiles: 5, team_members: 10, social_accounts: 8, ai_generations_per_month: 500 },
  BUSINESS: { business_profiles: 10, team_members: 25, social_accounts: 20, ai_generations_per_month: 2000 },
  AGENCY: { business_profiles: 50, team_members: 100, social_accounts: 50, ai_generations_per_month: 10000 },
};
