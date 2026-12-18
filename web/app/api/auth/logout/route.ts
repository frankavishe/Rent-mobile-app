import { NextResponse } from "next/server";

import { originAllowed } from "@/lib/origin";
import { safeNext } from "@/lib/safe-next";
import { clearSession } from "@/lib/session";

export async function POST(req: Request) {
  if (!originAllowed(req)) {
    return NextResponse.json({ detail: "Forbidden.", code: "bad_origin" }, { status: 403 });
  }
  const out = new NextResponse(null, { status: 204 });
  clearSession(out);
  return out;
}

/** GET: used when the API says the user is no longer staff; clears cookies and goes to sign-in. */
export async function GET(req: Request) {
  const url = new URL(req.url);
  const next = safeNext(url.searchParams.get("next"), "/en/dashboard");
  const locale = next.split("/")[1] === "sw" ? "sw" : "en";
  const login = new URL(`/${locale}/login`, req.url);
  login.searchParams.set("next", next);
  const out = NextResponse.redirect(login, 303);
  clearSession(out);
  return out;
}
