/**
 * The staff session lives only in httpOnly cookies set by the BFF (research R1, FR-006).
 * Browser scripts never see the tokens.
 */
import type { NextResponse } from "next/server";

export const ACCESS_COOKIE = "dd_staff_access";
export const REFRESH_COOKIE = "dd_staff_refresh";
export const ACCESS_MAX_AGE = 15 * 60;
export const REFRESH_MAX_AGE = 12 * 60 * 60;
// The refresh cookie reaches the BFF routes (/api/auth/* and the /api/staff/* proxy) but never
// a page request.
export const REFRESH_PATH = "/api";

export type Tokens = { access: string; refresh: string };

type CookieReader = { get(name: string): { value: string } | undefined };

function secure(): boolean {
  return (process.env.COOKIE_SECURE ?? "true").toLowerCase() !== "false";
}

export function setSession(res: NextResponse, tokens: Tokens): void {
  const base = { httpOnly: true, secure: secure(), sameSite: "strict" as const };
  res.cookies.set(ACCESS_COOKIE, tokens.access, { ...base, path: "/", maxAge: ACCESS_MAX_AGE });
  res.cookies.set(REFRESH_COOKIE, tokens.refresh, {
    ...base,
    path: REFRESH_PATH,
    maxAge: REFRESH_MAX_AGE,
  });
}

export function clearSession(res: NextResponse): void {
  const base = { httpOnly: true, secure: secure(), sameSite: "strict" as const, maxAge: 0 };
  res.cookies.set(ACCESS_COOKIE, "", { ...base, path: "/" });
  res.cookies.set(REFRESH_COOKIE, "", { ...base, path: REFRESH_PATH });
}

export function readAccess(cookies: CookieReader): string | undefined {
  return cookies.get(ACCESS_COOKIE)?.value || undefined;
}

export function readRefresh(cookies: CookieReader): string | undefined {
  return cookies.get(REFRESH_COOKIE)?.value || undefined;
}

/** Seconds until the JWT expires (unverified read of `exp`); 0 when unreadable. */
export function secondsLeft(jwt: string | undefined, now = Date.now()): number {
  if (!jwt) return 0;
  try {
    const payload = JSON.parse(Buffer.from(jwt.split(".")[1], "base64url").toString("utf8"));
    return typeof payload.exp === "number" ? payload.exp - Math.floor(now / 1000) : 0;
  } catch {
    return 0;
  }
}
