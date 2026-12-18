// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { proxyStaff } from "@/lib/proxy-handler";

function jwt(expInSeconds: number): string {
  const b64 = (o: object) => Buffer.from(JSON.stringify(o)).toString("base64url");
  return `${b64({ alg: "HS256" })}.${b64({ exp: Math.floor(Date.now() / 1000) + expInSeconds })}.sig`;
}

const ORIGIN = "http://localhost:3000";

function request(path: string, init: { method?: string; access?: string; refresh?: string; origin?: string | null; body?: string; type?: string } = {}) {
  const cookies = [init.access && `dd_staff_access=${init.access}`, init.refresh && `dd_staff_refresh=${init.refresh}`].filter(Boolean).join("; ");
  const headers: Record<string, string> = { host: "localhost:3000" };
  if (cookies) headers.cookie = cookies;
  if (init.origin !== null) headers.origin = init.origin ?? ORIGIN;
  if (init.type) headers["content-type"] = init.type;
  return new Request(`${ORIGIN}/api/staff/${path}`, { method: init.method ?? "GET", headers, body: init.body });
}

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  process.env.API_INTERNAL_URL = "http://api:8000";
});
afterEach(() => {
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

describe("proxyStaff", () => {
  it("adds the bearer token and the trailing slash, and passes the action header", async () => {
    const access = jwt(600);
    fetchMock.mockResolvedValueOnce(new Response('{"ok":true}', { status: 200, headers: { "content-type": "application/json", "x-staff-action": "5", "set-cookie": "x=1" } }));
    const res = await proxyStaff(request("listings?page=2", { access, refresh: "r" }), ["listings"]);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://api:8000/api/v1/staff/listings/?page=2");
    expect((init!.headers as Record<string, string>).Authorization).toBe(`Bearer ${access}`);
    expect(res.status).toBe(200);
    expect(res.headers.get("x-staff-action")).toBe("5");
    expect(res.headers.get("set-cookie")).toBeNull();
  });

  it("keeps file paths without a trailing slash", async () => {
    fetchMock.mockResolvedValueOnce(new Response("<svg/>", { status: 200 }));
    await proxyStaff(request("signs/1/qr.svg", { access: jwt(600) }), ["signs", "1", "qr.svg"]);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api:8000/api/v1/staff/signs/1/qr.svg");
  });

  it("refuses a mutating request from another origin", async () => {
    const res = await proxyStaff(request("listings", { method: "POST", access: jwt(600), origin: "https://evil.example", body: "{}", type: "application/json" }), ["listings"]);
    expect(res.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refuses a mutating request without an Origin", async () => {
    const res = await proxyStaff(request("listings", { method: "POST", access: jwt(600), origin: null, body: "{}", type: "application/json" }), ["listings"]);
    expect(res.status).toBe(403);
  });

  it("refreshes before the call when the access token is about to expire and sets new cookies", async () => {
    const fresh = jwt(900);
    fetchMock
      .mockResolvedValueOnce(Response.json({ access: fresh, refresh: "r2" }))
      .mockResolvedValueOnce(Response.json({ ok: true }));
    const res = await proxyStaff(request("me", { access: jwt(10), refresh: "r1" }), ["me"]);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api:8000/api/v1/staff/auth/token/refresh/");
    expect((fetchMock.mock.calls[1][1]!.headers as Record<string, string>).Authorization).toBe(`Bearer ${fresh}`);
    expect(res.status).toBe(200);
    const cookies = res.headers.getSetCookie().join("\n");
    expect(cookies).toContain("dd_staff_access=");
    expect(cookies).toContain("HttpOnly");
    expect(cookies).toMatch(/dd_staff_refresh=r2;.*Path=\/api/);
  });

  it("retries once after a 401 with a refreshed token", async () => {
    fetchMock
      .mockResolvedValueOnce(new Response("{}", { status: 401 }))
      .mockResolvedValueOnce(Response.json({ access: jwt(900), refresh: "r2" }))
      .mockResolvedValueOnce(Response.json({ ok: true }));
    const res = await proxyStaff(request("listings/1", { method: "PATCH", access: jwt(600), refresh: "r1", body: '{"title":"x"}', type: "application/json" }), ["listings", "1"]);
    expect(res.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[2][1]!.body).toBeInstanceOf(ArrayBuffer);
  });

  it("answers 401 and clears the cookies when the refresh fails", async () => {
    fetchMock.mockResolvedValueOnce(new Response("{}", { status: 401 }));
    const res = await proxyStaff(request("me", { refresh: "bad" }), ["me"]);
    expect(res.status).toBe(401);
    expect(res.headers.getSetCookie().join("\n")).toMatch(/dd_staff_access=;.*Max-Age=0/);
  });

  it("answers 401 without calling Django when there is no session", async () => {
    const res = await proxyStaff(request("me"), ["me"]);
    expect(res.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("streams multipart bodies", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ id: 1 }, { status: 201 }));
    const form = new FormData();
    form.append("kind", "photo");
    const body = new Request("http://x", { method: "POST", body: form });
    const req = new Request(`${ORIGIN}/api/staff/listings/1/media`, {
      method: "POST",
      headers: { host: "localhost:3000", origin: ORIGIN, cookie: `dd_staff_access=${jwt(600)}`, "content-type": body.headers.get("content-type")! },
      body: await body.arrayBuffer(),
    });
    const res = await proxyStaff(req, ["listings", "1", "media"]);
    expect(res.status).toBe(201);
    const init = fetchMock.mock.calls[0][1] as RequestInit & { duplex?: string };
    expect(init.duplex).toBe("half");
    expect(init.body).toBeInstanceOf(ReadableStream);
  });
});
