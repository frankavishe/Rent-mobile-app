import { apiInternalUrl } from "@/lib/backend";

/**
 * Public listing media (photos, posters, videos) as served by Django at /media/.
 * Staff serializers return relative /media/... URLs; this streams them at request time,
 * so API_INTERNAL_URL is read at runtime rather than baked into the build.
 */
export async function GET(req: Request, ctx: RouteContext<"/media/[...path]">) {
  const { path } = await ctx.params;
  if (path.some((segment) => segment === ".." || segment.includes("\\"))) {
    return new Response(null, { status: 404 });
  }
  const headers = new Headers();
  const range = req.headers.get("range");
  if (range) headers.set("range", range);
  const upstream = await fetch(`${apiInternalUrl()}/media/${path.map(encodeURIComponent).join("/")}`, { headers, cache: "no-store" });
  const out = new Headers();
  for (const name of ["content-type", "content-length", "content-range", "accept-ranges", "last-modified", "etag"]) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  out.set("cache-control", "private, max-age=300");
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
