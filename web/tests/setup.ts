import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import React from "react";
import { afterAll, afterEach, beforeAll, vi } from "vitest";

import { server } from "./msw/server";
import { nav } from "./nav-mock";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: nav.push, replace: nav.replace, refresh: nav.refresh, back: nav.back, prefetch: vi.fn() }),
  usePathname: () => `/en${nav.pathname}`,
  useSearchParams: () => new URLSearchParams(nav.search),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
  redirect: (url: string) => {
    throw new Error(`NEXT_REDIRECT ${url}`);
  },
}));

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) =>
    React.createElement("a", { href: `/en${href}`, ...rest }, children),
  usePathname: () => nav.pathname,
  useRouter: () => ({ push: nav.push, replace: nav.replace, refresh: nav.refresh }),
  redirect: vi.fn(),
  getPathname: ({ href }: { href: string }) => href,
}));

// Leaflet needs a real layout engine; the map is covered by the Playwright walk-through.
vi.mock("@/components/map-pin", async () => {
  const actual = await vi.importActual<typeof import("@/components/map-pin")>("@/components/map-pin");
  return {
    ...actual,
    MapPin: ({ value, onChange }: { value?: { lat: number; lng: number } | null; onChange?: (p: { lat: number; lng: number }) => void }) =>
      React.createElement(
        "button",
        { type: "button", "data-testid": "map-pin", onClick: () => onChange?.({ lat: -6.78, lng: 39.27 }) },
        value ? `${value.lat},${value.lng}` : "no pin",
      ),
  };
});

if (typeof window !== "undefined") Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false, media: query, onchange: null,
    addListener: vi.fn(), removeListener: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn(), dispatchEvent: vi.fn(),
  }),
});

beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterEach(() => {
  cleanup();
  server.resetHandlers();
  nav.reset();
});
afterAll(() => server.close());
