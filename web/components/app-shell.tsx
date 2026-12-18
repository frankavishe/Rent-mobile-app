"use client";

import { LogOutIcon, MenuIcon } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { useStaff } from "@/lib/meta-context";
import { cn } from "@/lib/utils";

import { NAV } from "./nav";

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const t = useTranslations("nav");
  const pathname = usePathname();
  const active = (href: string) =>
    href === "/listings" ? pathname === "/listings" || /^\/listings\/\d+/.test(pathname) || pathname === "/listings/new" : pathname === href || pathname.startsWith(`${href}/`);
  return (
    <nav aria-label={t("menu")} className="flex flex-col gap-4 p-3">
      {NAV.map((group) => (
        <div key={group.key} className="flex flex-col gap-1">
          {group.items.length > 1 && (
            <p className="px-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t(group.key)}
            </p>
          )}
          {group.items.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={active(item.href) ? "page" : undefined}
              className={cn(
                "rounded-md px-2 py-1.5 text-sm hover:bg-muted",
                active(item.href) && "bg-muted font-medium",
              )}
            >
              {t(item.key)}
            </Link>
          ))}
        </div>
      ))}
    </nav>
  );
}

function LanguageSwitch() {
  const t = useTranslations("nav");
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  return (
    <label className="flex items-center gap-1 text-sm">
      <span className="sr-only">{t("language")}</span>
      <select
        aria-label={t("language")}
        className="h-8 rounded-md border bg-background px-2 text-sm"
        value={locale}
        onChange={(e) => {
          const query = typeof window === "undefined" ? "" : window.location.search;
          router.replace(`${pathname}${query}`, { locale: e.target.value });
        }}
      >
        <option value="en">{t("english")}</option>
        <option value="sw">{t("swahili")}</option>
      </select>
    </label>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const { user } = useStaff();
  const locale = useLocale();
  const [open, setOpen] = useState(false);

  async function signOut() {
    await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
    window.location.assign(`/${locale}/login`);
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 border-r bg-background md:block" data-testid="sidebar">
        <div className="border-b px-4 py-3 font-semibold">{t("common.appName")}</div>
        <NavLinks />
      </aside>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" className="w-72 p-0" data-testid="nav-drawer">
          <SheetTitle className="border-b px-4 py-3">{t("common.appName")}</SheetTitle>
          <NavLinks onNavigate={() => setOpen(false)} />
        </SheetContent>
      </Sheet>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex items-center gap-2 border-b bg-background px-3 py-2">
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            aria-label={t("nav.menu")}
            onClick={() => setOpen(true)}
          >
            <MenuIcon />
          </Button>
          <span className="font-semibold md:hidden">{t("common.appName")}</span>
          <div className="ml-auto flex items-center gap-2">
            <span className="hidden text-sm text-muted-foreground sm:inline">
              {t("nav.signedInAs", { name: user.full_name || user.phone })}
            </span>
            <LanguageSwitch />
            <Button variant="outline" size="sm" onClick={signOut}>
              <LogOutIcon /> {t("nav.signOut")}
            </Button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 p-3 md:p-6">{children}</main>
      </div>
    </div>
  );
}
