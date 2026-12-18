import { describe, expect, it } from "vitest";

import { formatTsh } from "@/lib/money";
import { formatDate, formatDateTime, formatTime } from "@/lib/time";

describe("formatTsh", () => {
  it("groups whole shillings", () => {
    expect(formatTsh(1234567)).toBe("TSh 1,234,567");
    expect(formatTsh(0)).toBe("TSh 0");
    expect(formatTsh(-5000)).toBe("-TSh 5,000");
  });

  it("refuses fractions", () => {
    expect(() => formatTsh(10.5)).toThrow();
  });
});

describe("EAT time", () => {
  it("shows UTC instants in Dar es Salaam time", () => {
    // 21:30 UTC is 00:30 the next day in EAT (UTC+3).
    expect(formatTime("2026-12-01T21:30:00Z")).toBe("00:30");
    expect(formatDateTime("2026-12-01T21:30:00Z")).toContain("2 Dec 2026");
  });

  it("never shifts a bare calendar date", () => {
    expect(formatDate("2026-12-01")).toBe("1 Dec 2026");
  });

  it("dashes missing values", () => {
    expect(formatDateTime(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
  });

  it("formats Swahili", () => {
    expect(formatDate("2026-12-01", "sw")).toMatch(/2026/);
  });
});
