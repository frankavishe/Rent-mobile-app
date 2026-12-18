"use client";

import { useTranslations } from "next-intl";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Link } from "@/i18n/navigation";
import type { Dashboard } from "@/lib/types";

type CountKey = Exclude<keyof Dashboard, "by_app">;

/** Where each card leads. Cards for areas without screens yet show the count only. */
export const CARD_LINKS: Partial<Record<CountKey, string>> = {
  listings_draft: "/listings?status=draft",
  visits_submitted: "/scouting/visits?status=submitted",
  requests_new: "/scouting/requests?status=new",
};

const GROUPS: { key: string; cards: CountKey[] }[] = [
  { key: "groupListings", cards: ["listings_draft", "visits_submitted", "requests_new"] },
  { key: "groupViewings", cards: ["viewings_today", "deals_requested", "deals_awaiting_landlord"] },
  { key: "groupMoney", cards: ["payouts_failed", "payouts_needs_details", "refunds_failed"] },
  { key: "groupServices", cards: ["rent_overdue", "moves_to_quote", "financing_awaiting_decision", "commissions_owed"] },
];

const BY_APP: Partial<Record<CountKey, keyof Dashboard["by_app"]>> = {
  payouts_failed: "payouts_failed",
  payouts_needs_details: "payouts_needs_details",
  refunds_failed: "refunds_failed",
};

export function DashboardCards({ data }: { data: Dashboard }) {
  const t = useTranslations("dashboard");
  return (
    <div className="flex flex-col gap-6">
      {GROUPS.map((group) => (
        <section key={group.key} className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">{t(group.key)}</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {group.cards.map((key) => {
              const href = CARD_LINKS[key];
              const breakdown = BY_APP[key] ? data.by_app[BY_APP[key]!] : null;
              const body = (
                <Card className={href ? "h-full transition hover:ring-2 hover:ring-primary/30" : "h-full"} data-card={key}>
                  <CardHeader>
                    <CardTitle className="text-sm font-medium">{t(key)}</CardTitle>
                  </CardHeader>
                  <CardContent className="flex flex-col gap-1">
                    <span className="text-3xl font-semibold" data-testid={`count-${key}`}>{data[key]}</span>
                    {breakdown && data[key] > 0 && (
                      <ul className="text-xs text-muted-foreground" aria-label={t("byApp")}>
                        {Object.entries(breakdown)
                          .filter(([, n]) => n > 0)
                          .map(([app, n]) => (
                            <li key={app}>{t(`app_${app}`)}: {n}</li>
                          ))}
                      </ul>
                    )}
                    {!href && <span className="text-xs text-muted-foreground">{t("notYetInWeb")}</span>}
                  </CardContent>
                </Card>
              );
              return href ? (
                <Link key={key} href={href} className="block">{body}</Link>
              ) : (
                <div key={key}>{body}</div>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
