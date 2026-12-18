/**
 * The `/api/staff/*` proxy to Django (research R1, R7, R10). Exported from a lib module so the
 * BFF tests can call it with a mocked `fetch`.
 */
import { NextResponse } from "next/server";

import { refreshTokens, staffApiUrl } from "./backend";
import { originAllowed } from "./origin";
import { clearSession, readAccess, readRefresh, secondsLeft, setSession, type Tokens } from "./session";

const PASS_HEADERS = ["content-type", "content-disposition", "cache-control", "x-staff-action", "x-content-type-options"];
const BUFFER_LIMIT = 1024 * 1024;

type CookieJar = { get(name: string): { value: string } | undefined };

function cookieJar(req: Request): CookieJar {
  const raw = req.headers.get("cookie") ?? "";
  const map = new Map<string, string>();
  for (const part of raw.split(";")) {
    const [k, ...v] = part.trim().split("=");
    if (k) map.set(k, decodeURIComponent(v.join("=")));
  }
  return { get: (name) => (map.has(name) ? { value: map.get(name)! } : undefined) };
}

function streamable(req: Request): boolean {
  const type = req.headers.get("content-type") ?? "";
  const length = Number(req.headers.get("content-length") ?? "0");
  return type.startsWith("multipart/") || length > BUFFER_LIMIT;
}

export async function proxyStaff(req: Request, path: string[]): Promise<Response> {
  if (!originAllowed(req)) {
    return NextResponse.json({ detail: "Forbidden.", code: "bad_origin" }, { status: 403 });
  }
  const jar = cookieJar(req);
  let access = readAccess(jar);
  const refresh = readRefresh(jar);
  let rotated: Tokens | null = null;

  const unauthorized = () => {
    const out = NextResponse.json({ detail: "Sign in again.", code: "not_authenticated" }, { status: 401 });
    clearSession(out);
    return out;
  };

  // Refresh first when the access token is gone or about to expire: a streamed body can't be
  // sent twice.
  if (secondsLeft(access) < 30) {
    rotated = await refreshTokens(refresh);
    if (!rotated) return unauthorized();
    access = rotated.access;
  }

  const url = new URL(req.url);
  // Django routes end with "/" (files such as qr.svg don't).
  const joined = path.map(encodeURIComponent).join("/");
  const last = path[path.length - 1] ?? "";
  const target = staffApiUrl(last.includes(".") ? joined : `${joined}/`) + url.search;
  const method = req.method;
  const hasBody = !["GET", "HEAD"].includes(method);
  const stream = hasBody && streamable(req);
  const buffered = hasBody && !stream ? await req.arrayBuffer() : undefined;

  const send = (token: string) => {
    const headers: Record<string, string> = { Authorization: `Bearer ${token}`, Accept: req.headers.get("accept") ?? "*/*" };
    const type = req.headers.get("content-type");
    if (type) headers["Content-Type"] = type;
    if (stream && req.headers.get("content-length")) headers["Content-Length"] = req.headers.get("content-length")!;
    const init: RequestInit & { duplex?: "half" } = { method, headers, cache: "no-store", redirect: "manual" };
    if (stream) {
      init.body = req.body;
      init.duplex = "half";
    } else if (buffered !== undefined) {
      init.body = buffered;
    }
    return fetch(target, init);
  };

  let upstream = await send(access!);
  if (upstream.status === 401 && !stream && !rotated) {
    rotated = await refreshTokens(refresh);
    if (!rotated) return unauthorized();
    upstream = await send(rotated.access);
  }
  if (upstream.status === 401) return unauthorized();

  const headers = new Headers();
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  const out = new NextResponse(upstream.status === 204 ? null : upstream.body, {
    status: upstream.status,
    headers,
  });
  if (rotated) setSession(out, rotated);
  return out;
}
