import { describe, expect, it } from "vitest";

import {
  canManageSocial,
  canSchedulePosts,
  formatTime,
  isSameDay,
  parseServerDate,
  PUBLISHING_STATUS_LABELS,
  PUBLISHING_STATUS_TONES,
  SOCIAL_STATUS_LABELS,
  SOCIAL_STATUS_TONES,
} from "@/lib/publishing";

describe("social and publishing helpers", () => {
  it("labels every social account status", () => {
    expect(Object.keys(SOCIAL_STATUS_LABELS)).toEqual([
      "CONNECTED",
      "NEEDS_REAUTH",
      "DISCONNECTED",
      "ERROR",
    ]);
    for (const tone of Object.values(SOCIAL_STATUS_TONES)) {
      expect(["success", "warning", "neutral", "danger"]).toContain(tone);
    }
  });

  it("labels every publishing status", () => {
    expect(Object.keys(PUBLISHING_STATUS_LABELS)).toEqual([
      "SCHEDULED",
      "PUBLISHING",
      "PUBLISHED",
      "FAILED",
      "CANCELLED",
    ]);
    for (const tone of Object.values(PUBLISHING_STATUS_TONES)) {
      expect(["brand", "warning", "success", "danger", "neutral"]).toContain(tone);
    }
  });

  it("enforces connection and scheduling role rules", () => {
    expect(canManageSocial("OWNER")).toBe(true);
    expect(canManageSocial("MARKETING_MANAGER")).toBe(true);
    expect(canManageSocial("CONTENT_CREATOR")).toBe(false);
    expect(canManageSocial(null)).toBe(false);

    expect(canSchedulePosts("MARKETING_MANAGER")).toBe(true);
    expect(canSchedulePosts("CONTENT_CREATOR")).toBe(true);
    expect(canSchedulePosts("ANALYST")).toBe(false);
  });
});

describe("date helpers", () => {
  it("formats empty times as an em dash", () => {
    expect(formatTime(null)).toBe("—");
    expect(formatTime(undefined)).toBe("—");
    expect(formatTime("2026-01-02T12:00:00Z")).not.toBe("—");
  });

  it("treats timezone-less server timestamps as UTC", () => {
    expect(parseServerDate("2026-01-02T12:00:00").toISOString()).toBe(
      "2026-01-02T12:00:00.000Z",
    );
    expect(parseServerDate("2026-01-02T12:00:00Z").toISOString()).toBe(
      "2026-01-02T12:00:00.000Z",
    );
    expect(parseServerDate("2026-01-02T12:00:00+02:00").toISOString()).toBe(
      "2026-01-02T10:00:00.000Z",
    );
  });

  it("compares calendar days", () => {
    expect(isSameDay(new Date(2026, 4, 1, 9), new Date(2026, 4, 1, 23))).toBe(true);
    expect(isSameDay(new Date(2026, 4, 1), new Date(2026, 4, 2))).toBe(false);
  });
});
