"use client";

import { useLocale, useTranslations } from "next-intl";

import { type ActionItem, ActionBar } from "@/components/action-bar";
import { HistoryPanel } from "@/components/history-panel";
import { StatusChip } from "@/components/status-chip";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatTsh } from "@/lib/money";
import { formatDate, formatDateTime } from "@/lib/time";
import type { ListingDetail, Neighbourhood } from "@/lib/types";

import { BlockedDatesEditor } from "./blocked-dates-editor";
import { ListingForm } from "./listing-form";
import { MediaManager } from "./media-manager";
import { WindowsEditor } from "./windows-editor";

const ACTIONS = ["mark_verified", "mark_rented", "unpublish", "create_sign"] as const;
const PATHS: Record<(typeof ACTIONS)[number], string> = {
  mark_verified: "mark-verified",
  mark_rented: "mark-rented",
  unpublish: "unpublish",
  create_sign: "create-sign",
};

export function ListingDetailView({ listing, neighbourhoods }: { listing: ListingDetail; neighbourhoods: Neighbourhood[] }) {
  const t = useTranslations("listings");
  const locale = useLocale();
  const items: ActionItem[] = ACTIONS.map((key) => ({
    key,
    label: t(`action_${key}`),
    description: t(`confirm_${key}`),
    path: `listings/${listing.id}/${PATHS[key]}/`,
    destructive: key === "unpublish",
    successMessage: t(`done_${key}`),
  }));

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold">{listing.title}</h1>
          <StatusChip status={listing.status} />
        </div>
        <p className="text-sm text-muted-foreground">
          {listing.neighbourhood_name} · {formatTsh(listing.rent_tsh)} · {listing.landlord.full_name}
        </p>
        {listing.verified_by && listing.verified_at && (
          <p className="text-sm text-muted-foreground">
            {t("verifiedBy", { name: listing.verified_by.full_name, date: formatDateTime(listing.verified_at, locale) })}
          </p>
        )}
        {listing.source === "scout" && (
          <p className="rounded-md border border-sky-200 bg-sky-50 p-2 text-sm">
            {t("scoutSource")}
            {listing.verified_scout && ` ${t("scoutedBy", { name: listing.verified_scout.full_name })}`}
          </p>
        )}
        <ActionBar items={items} allowed={listing.allowed_actions} />
      </div>

      <Tabs defaultValue="details">
        <TabsList className="flex-wrap">
          <TabsTrigger value="details">{t("tabDetails")}</TabsTrigger>
          <TabsTrigger value="media">{t("tabMedia")} ({listing.media_count})</TabsTrigger>
          <TabsTrigger value="windows">{t("tabWindows")}</TabsTrigger>
          <TabsTrigger value="blocked">{t("tabBlocked")}</TabsTrigger>
          <TabsTrigger value="signs">{t("tabSigns")}</TabsTrigger>
          <TabsTrigger value="history">{t("tabHistory")}</TabsTrigger>
        </TabsList>
        <TabsContent value="details" className="pt-4">
          <ListingForm key={listing.updated_at} listing={listing} neighbourhoods={neighbourhoods} />
        </TabsContent>
        <TabsContent value="media" className="pt-4">
          <MediaManager listingId={listing.id} media={listing.media} />
        </TabsContent>
        <TabsContent value="windows" className="pt-4">
          <WindowsEditor key={JSON.stringify(listing.windows)} listingId={listing.id} windows={listing.windows} />
        </TabsContent>
        <TabsContent value="blocked" className="pt-4">
          <BlockedDatesEditor key={JSON.stringify(listing.blocked_dates)} listingId={listing.id} dates={listing.blocked_dates} />
        </TabsContent>
        <TabsContent value="signs" className="pt-4">
          {listing.signs.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("signsEmpty")}</p>
          ) : (
            <ul className="flex flex-col gap-2" data-testid="signs">
              {listing.signs.map((sign) => (
                <li key={sign.id} className="flex flex-wrap items-center gap-3 rounded-md border bg-background p-3 text-sm">
                  <span className="font-mono font-semibold">{sign.display_code}</span>
                  <StatusChip status={sign.status} />
                  <span>{t("signScans")}: {sign.scan_count}</span>
                  <span>{t("signLastScan")}: {formatDate(sign.last_scan_at, locale)}</span>
                  <a href={sign.link} target="_blank" rel="noreferrer" className="underline">{t("signLink")}</a>
                </li>
              ))}
            </ul>
          )}
        </TabsContent>
        <TabsContent value="history" className="pt-4">
          <HistoryPanel objectType="listings.listing" objectId={listing.id} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
