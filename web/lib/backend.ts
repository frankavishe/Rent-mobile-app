/** Server-side only: where the BFF reaches Django. */
export function apiInternalUrl(): string {
  return (process.env.API_INTERNAL_URL ?? "http://localhost:8000").replace(/\/$/, "");
}

export function staffApiUrl(path: string): string {
  return `${apiInternalUrl()}/api/v1/staff/${path.replace(/^\//, "")}`;
}

export type RefreshResult = { access: string; refresh: string } | null;

export async function refreshTokens(refresh: string | undefined): Promise<RefreshResult> {
  if (!refresh) return null;
  try {
    const res = await fetch(staffApiUrl("auth/token/refresh/"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    if (!res.ok) return null;
    const body = await res.json();
    return typeof body.access === "string" && typeof body.refresh === "string" ? body : null;
  } catch {
    return null;
  }
}
