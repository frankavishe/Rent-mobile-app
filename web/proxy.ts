/**
 * Locale routing (next-intl) and the session gate (contracts/web-routes.md). Pages need the
 * access cookie; without it the request goes through `/api/auth/refresh`, which renews the
 * session from the refresh cookie (path /api) or sends the user to sign in.
 */
import { NextRequest, NextResponse } from "next/server";
import createMiddleware from "next-intl/middleware";

import { routing } from "./i18n/routing";
import { PATH_HEADER } from "./lib/api.server-constants";
import { ACCESS_COOKIE } from "./lib/session";

const intl = createMiddleware(routing);

const PUBLIC_PAGES = new Set(["login"]);

export default function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const [, locale, page] = pathname.split("/");
  const isLocalized = (routing.locales as readonly string[]).includes(locale);

  if (isLocalized && !PUBLIC_PAGES.has(page ?? "") && !request.cookies.get(ACCESS_COOKIE)?.value) {
    const refresh = new URL("/api/auth/refresh", request.url);
    refresh.searchParams.set("next", pathname + search);
    return NextResponse.redirect(refresh);
  }

  // Let server components know the current path (for `?next=` after a refresh).
  const headers = new Headers(request.headers);
  headers.set(PATH_HEADER, pathname + search);
  return intl(new NextRequest(request, { headers }));
}

export const config = {
  matcher: ["/((?!api|_next|media|.*\\..*).*)"],
};
