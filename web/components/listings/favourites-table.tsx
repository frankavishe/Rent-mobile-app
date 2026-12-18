"use client";

import { useLocale, useTranslations } from "next-intl";

import { type Column, DataTable } from "@/components/data-table";
import { formatDateTime } from "@/lib/time";
import type { Favourite } from "@/lib/types";

export function FavouritesTable({ rows, count }: { rows: Favourite[]; count: number }) {
  const t = useTranslations("favourites");
  const locale = useLocale();
  const columns: Column<Favourite>[] = [
    { id: "listing", header: t("colListing"), cell: (r) => <a className="underline" href={`/${locale}/listings/${r.listing}`}>{r.listing_title}</a> },
    { id: "user", header: t("colUser"), cell: (r) => `${r.user.full_name || "—"} · ${r.user.phone}` },
    { id: "created", header: t("colCreated"), cell: (r) => formatDateTime(r.created_at, locale) },
  ];
  return (
    <DataTable
      rows={rows}
      count={count}
      columns={columns}
      rowId={(r) => r.id}
      searchable={false}
      filters={[{ key: "listing", label: t("filterListing"), type: "text" }]}
    />
  );
}
