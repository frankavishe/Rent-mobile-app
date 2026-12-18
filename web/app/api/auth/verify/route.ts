import { NextResponse } from "next/server";

import { staffApiUrl } from "@/lib/backend";
import { originAllowed } from "@/lib/origin";
import { setSession } from "@/lib/session";

export async function POST(req: Request) {
  if (!originAllowed(req)) {
    return NextResponse.json({ detail: "Forbidden.", code: "bad_origin" }, { status: 403 });
  }
  const { phone, code } = await req.json().catch(() => ({ phone: "", code: "" }));
  const res = await fetch(staffApiUrl("auth/otp/verify/"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone, code }),
    cache: "no-store",
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) return NextResponse.json(body, { status: res.status });
  // The tokens go into httpOnly cookies only; the browser gets the user.
  const out = NextResponse.json({ user: body.user });
  setSession(out, { access: body.access, refresh: body.refresh });
  return out;
}
