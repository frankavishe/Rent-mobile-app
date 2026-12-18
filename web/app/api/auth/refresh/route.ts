import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { refreshTokens } from "@/lib/backend";
import { originAllowed } from "@/lib/origin";
import { safeNext } from "@/lib/safe-next";
import { clearSession, readRefresh, setSession } from "@/lib/session";

function localeOf(path: string): string {
  const first = path.split("/")[1];
  return first === "sw" ? "sw" : "en";
}

/** GET: page navigation (server components and the session gate) → back to `next` or sign-in. */
export async function GET(req: Request) {
  const url = new URL(req.url);
  const next = safeNext(url.searchParams.get("next"), "/en/dashboard");
  const tokens = await refreshTokens(readRefresh(await cookies()));
  if (!tokens) {
    const login = new URL(`/${localeOf(next)}/login`, req.url);
    login.searchParams.set("next", next);
    const out = NextResponse.redirect(login, 303);
    clearSession(out);
    return out;
  }
  const out = NextResponse.redirect(new URL(next, req.url), 303);
  setSession(out, tokens);
  return out;
}

/** POST: explicit refresh from the client. */
export async function POST(req: Request) {
  if (!originAllowed(req)) {
    return NextResponse.json({ detail: "Forbidden.", code: "bad_origin" }, { status: 403 });
  }
  const tokens = await refreshTokens(readRefresh(await cookies()));
  if (!tokens) {
    const out = NextResponse.json({ detail: "Sign in again.", code: "token_not_valid" }, { status: 401 });
    clearSession(out);
    return out;
  }
  const out = new NextResponse(null, { status: 204 });
  setSession(out, tokens);
  return out;
}
