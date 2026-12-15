import { describe, expect, it } from "vitest";

import {
  cn,
  countryName,
  firstName,
  formatDate,
  formatDateTime,
  getErrorMessage,
  humanizeAction,
  initials,
  PLAN_LIMITS,
  PLAN_LABELS,
  ROLE_LABELS,
} from "@/lib/utils";

describe("cn", () => {
  it("joins truthy classes and skips falsy values", () => {
    expect(cn("a", false, null, undefined, "b")).toBe("a b");
    expect(cn()).toBe("");
  });
});

describe("initials", () => {
  it("takes the first letter of up to two name parts", () => {
    expect(initials("Aline Uwase")).toBe("AU");
    expect(initials("ViralPilot")).toBe("V");
    expect(initials("  spaced   name extra ")).toBe("SN");
  });
});

describe("firstName", () => {
  it("returns the first name token", () => {
    expect(firstName("Aline Uwase")).toBe("Aline");
    expect(firstName("  Single ")).toBe("Single");
  });
});

describe("formatDate and formatDateTime", () => {
  it("returns an em dash for empty values", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
    expect(formatDate("")).toBe("—");
    expect(formatDateTime(null)).toBe("—");
  });

  it("formats ISO dates without throwing", () => {
    expect(formatDate("2026-01-02T12:00:00Z")).toMatch(/2026/);
    expect(formatDateTime("2026-01-02T12:00:00Z")).not.toBe("—");
  });
});

describe("humanizeAction", () => {
  it("turns audit action ids into readable labels", () => {
    expect(humanizeAction("publishing.failed")).toBe("Publishing · Failed");
    expect(humanizeAction("campaign.post_attached")).toBe("Campaign · Post Attached");
  });
});

describe("getErrorMessage", () => {
  it("prefers Error messages and falls back to a generic message", () => {
    expect(getErrorMessage(new Error("Boom"))).toBe("Boom");
    expect(getErrorMessage("plain string")).toBe("Something went wrong. Please try again.");
    expect(getErrorMessage(null)).toBe("Something went wrong. Please try again.");
  });
});

describe("countryName", () => {
  it("maps known country codes and passes unknown codes through", () => {
    expect(countryName("RW")).toBe("Rwanda");
    expect(countryName("XX")).toBe("XX");
  });
});

describe("plan and role labels", () => {
  it("covers every plan tier and role", () => {
    expect(Object.keys(PLAN_LABELS)).toEqual([
      "FREE",
      "STARTER",
      "PROFESSIONAL",
      "BUSINESS",
      "AGENCY",
    ]);
    expect(Object.keys(ROLE_LABELS)).toEqual([
      "OWNER",
      "ADMIN",
      "MARKETING_MANAGER",
      "CONTENT_CREATOR",
      "ANALYST",
    ]);
  });

  it("keeps plan limits monotonic across tiers", () => {
    const tiers = ["FREE", "STARTER", "PROFESSIONAL", "BUSINESS", "AGENCY"] as const;
    for (let index = 1; index < tiers.length; index += 1) {
      const previous = PLAN_LIMITS[tiers[index - 1]];
      const current = PLAN_LIMITS[tiers[index]];
      expect(current.business_profiles).toBeGreaterThanOrEqual(previous.business_profiles);
      expect(current.team_members).toBeGreaterThanOrEqual(previous.team_members);
      expect(current.social_accounts).toBeGreaterThanOrEqual(previous.social_accounts);
      expect(current.ai_generations_per_month).toBeGreaterThanOrEqual(
        previous.ai_generations_per_month,
      );
    }
  });
});
