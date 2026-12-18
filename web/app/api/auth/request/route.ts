import { NextResponse } from "next/server";

import { staffApiUrl } from "@/lib/backend";
import { originAllowed } from "@/lib/origin";
import { allow, clientIp } from "@/lib/rate-limit";

export async function POST(req: Request) {
  if (!originAllowed(req)) {
    return NextResponse.json({ detail: "Forbidden.", code: "bad_origin" }, { status: 403 });
  }
  if (!allow(`otp:${clientIp(req)}`)) {
    return NextResponse.json(
      { detail: "Too many code requests. Try again later.", code: "otp_rate_limited" },
      { status: 429 },
    );
  }
  const { phone } = await req.json().catch(() => ({ phone: "" }));
  const res = await fetch(staffApiUrl("auth/otp/request/"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone }),
    cache: "no-store",
  });
  return NextResponse.json(await res.json().catch(() => ({})), { status: res.status });
}
