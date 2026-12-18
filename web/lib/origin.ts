/** The web's own origin: WEB_ORIGIN if set, else the request's Host. */
export function ownOrigin(req: Request): string {
  if (process.env.WEB_ORIGIN) return process.env.WEB_ORIGIN.replace(/\/$/, "");
  const url = new URL(req.url);
  const host = req.headers.get("x-forwarded-host") ?? req.headers.get("host") ?? url.host;
  const proto = req.headers.get("x-forwarded-proto") ?? url.protocol.replace(":", "");
  return `${proto}://${host}`;
}

/** Same-origin check: mutating requests must carry our Origin; reads may omit it. */
export function originAllowed(req: Request): boolean {
  const origin = req.headers.get("origin");
  if (!origin) return req.method === "GET" || req.method === "HEAD";
  return origin === ownOrigin(req);
}
