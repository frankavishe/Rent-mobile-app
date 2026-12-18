/** Shared state for the next/navigation and @/i18n/navigation mocks (tests/setup.ts). */
import { vi } from "vitest";

export const nav = {
  pathname: "/dashboard",
  search: "",
  push: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
  back: vi.fn(),
  reset() {
    this.pathname = "/dashboard";
    this.search = "";
    this.push.mockReset();
    this.replace.mockReset();
    this.refresh.mockReset();
    this.back.mockReset();
  },
};
