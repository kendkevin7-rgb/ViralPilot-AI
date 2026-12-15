import { describe, expect, it } from "vitest";

import {
  advancedAnalyticsIncluded,
  aiAssistantIncluded,
  canManageBilling,
  canManageMarketing,
  planAtLeast,
  reportExportIncluded,
} from "@/lib/plans";

describe("planAtLeast", () => {
  it("orders plans from FREE to AGENCY", () => {
    expect(planAtLeast("FREE", "FREE")).toBe(true);
    expect(planAtLeast("STARTER", "FREE")).toBe(true);
    expect(planAtLeast("PROFESSIONAL", "BUSINESS")).toBe(false);
    expect(planAtLeast("BUSINESS", "PROFESSIONAL")).toBe(true);
    expect(planAtLeast("AGENCY", "AGENCY")).toBe(true);
  });

  it("rejects null or undefined plans", () => {
    expect(planAtLeast(null, "FREE")).toBe(false);
    expect(planAtLeast(undefined, "FREE")).toBe(false);
  });
});

describe("feature gates", () => {
  it("unlocks analytics and assistant from Professional upward", () => {
    expect(advancedAnalyticsIncluded("STARTER")).toBe(false);
    expect(advancedAnalyticsIncluded("PROFESSIONAL")).toBe(true);
    expect(advancedAnalyticsIncluded("BUSINESS")).toBe(true);
    expect(aiAssistantIncluded("STARTER")).toBe(false);
    expect(aiAssistantIncluded("PROFESSIONAL")).toBe(true);
    expect(aiAssistantIncluded(null)).toBe(false);
  });

  it("requires Business for report export", () => {
    expect(reportExportIncluded("PROFESSIONAL")).toBe(false);
    expect(reportExportIncluded("BUSINESS")).toBe(true);
    expect(reportExportIncluded("AGENCY")).toBe(true);
  });
});

describe("role gates", () => {
  it("allows managers to manage marketing", () => {
    expect(canManageMarketing("OWNER")).toBe(true);
    expect(canManageMarketing("ADMIN")).toBe(true);
    expect(canManageMarketing("MARKETING_MANAGER")).toBe(true);
    expect(canManageMarketing("CONTENT_CREATOR")).toBe(false);
    expect(canManageMarketing("ANALYST")).toBe(false);
    expect(canManageMarketing(null)).toBe(false);
  });

  it("reserves billing for owners", () => {
    expect(canManageBilling("OWNER")).toBe(true);
    expect(canManageBilling("ADMIN")).toBe(false);
    expect(canManageBilling(undefined)).toBe(false);
  });
});
