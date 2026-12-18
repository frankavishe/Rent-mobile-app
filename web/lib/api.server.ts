/**
 * Server components fetch the staff API directly (research R1). A missing or expired session
 * goes through `/api/auth/refresh`, which refreshes the cookies or sends the user to sign in.
 */
import { cookies, headers } from "next/headers";
import { notFound, redirect } from "next/navigation";

import { staffApiUrl } from "./backend";
import { readAccess } from "./session";
import type { Paged } from "./types";

export { PATH_HEADER } from "./api.server-constants";
import { PATH_HEADER } from "./api.server-constants";

async function currentPath(): Promise<string> {
  return (await headers()).get(PATH_HEADER) ?? "/";
}

export async function refreshRedirect(): Promise<never> {
  redirect(`/api/auth/refresh?next=${encodeURIComponent(await currentPath())}`);
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const access = readAccess(await cookies());
  if (!access) return refreshRedirect();
  const res = await fetch(staffApiUrl(path), {
    ...init,
    headers: { ...(init.headers ?? {}), Authorization: `Bearer ${access}` },
    cache: "no-store",
  });
  if (res.status === 401) return refreshRedirect();
  if (res.status === 403) {
    const body = await res.clone().json().catch(() => ({}));
    if (body?.code === "not_staff") {
      redirect(`/api/auth/logout?next=${encodeURIComponent(await currentPath())}`);
    }
  }
  return res;
}

export async function getOne<T>(path: string): Promise<T> {
  const res = await apiFetch(path);
  if (res.status === 404) notFound();
  if (!res.ok) throw new Error(`GET ${path} failed with ${res.status}`);
  return (await res.json()) as T;
}

export function toQuery(query: Record<string, string | string[] | undefined> = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === "") continue;
    for (const v of Array.isArray(value) ? value : [value]) params.append(key, v);
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

export async function getList<T>(
  path: string,
  query: Record<string, string | string[] | undefined> = {},
): Promise<Paged<T>> {
  return getOne<Paged<T>>(`${path}${toQuery(query)}`);
}
