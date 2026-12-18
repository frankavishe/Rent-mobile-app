import { describe, expect, it } from "vitest";

import en from "@/messages/en.json";
import sw from "@/messages/sw.json";

function keys(obj: Record<string, unknown>, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    v && typeof v === "object" ? keys(v as Record<string, unknown>, `${prefix}${k}.`) : [`${prefix}${k}`],
  );
}

function leaf(obj: Record<string, unknown>, key: string): string {
  return key.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], obj) as string;
}

const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\s*[,}]/g)].map((m) => m[1]).sort();

describe("message files", () => {
  it("have the same keys in English and Swahili", () => {
    expect(keys(sw).sort()).toEqual(keys(en).sort());
  });

  it("have no empty strings", () => {
    for (const key of keys(en)) expect(leaf(en, key), `en ${key}`).not.toBe("");
    for (const key of keys(sw)) expect(leaf(sw, key), `sw ${key}`).not.toBe("");
  });

  it("use the same placeholders in both languages", () => {
    for (const key of keys(en)) {
      expect(placeholders(leaf(sw, key)), key).toEqual(placeholders(leaf(en, key)));
    }
  });
});
