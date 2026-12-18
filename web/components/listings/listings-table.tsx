"use client";

import { useTranslations } from "next-intl";

import { type Column, DataTable } from "@/components/data-table";
import { StatusChip } from "@/components/status-chip";
import { LISTING_STATUSES } from "@/lib/listing-options";
import { formatTsh } from "@/lib/money";
import type { ListingRow, Neighbourhood } from "@/lib/types";

export function ListingsTable({ rows, count, neighbourhoods, plain = false }: { rows: ListingRow[]; count: number; neighbourhoods: Neighbourhood[]; plain?: boolean }) {
  const t = useTranslations("listings");
  const ts = useTranslations("status");
  const columns: Column<ListingRow>[] = [
    { id: "title", header: t("colTitle"), cell: (r) => r.title },
    { id: "neighbourhood", header: t("colNeighbourhood"), cell: (r) => r.neighbourhood },
    { id: "rent", header: t("colRent"), cell: (r) => formatTsh(r.rent_tsh), className: "text-right" },
    { id: "status", header: t("colStatus"), cell: (r) => <StatusChip status={r.status} /> },
    { id: "media", header: t("colMedia"), cell: (r) => r.media_count, className: "text-right" },
    { id: "source", header: t("colSource"), cell: (r) => t(`source_${r.source}`) },
    { id: "naa", header: t("colNaa"), cell: (r) => (r.not_as_advertised_count ? <span className="font-semibold text-destructive">{r.not_as_advertised_count}</span> : "0"), className: "text-right" },
  ];
  return (
    <DataTable
      rows={rows}
      count={count}
      columns={columns}
      rowId={(r) => r.id}
      rowHref={(r) => `/listings/${r.id}`}
      searchable={!plain}
      pageSize={plain ? 100 : 20}
      filters={plain ? [] : [
        { key: "status", label: t("filterStatus"), type: "select", options: LISTING_STATUSES.map((s) => ({ value: s, label: ts(s) })) },
        { key: "neighbourhood", label: t("filterNeighbourhood"), type: "select", options: neighbourhoods.map((n) => ({ value: String(n.id), label: n.name })) },
        { key: "source", label: t("filterSource"), type: "select", options: [{ value: "staff", label: t("source_staff") }, { value: "scout", label: t("source_scout") }] },
        { key: "has_media", label: t("filterHasMedia"), type: "boolean" },
        { key: "not_as_advertised", label: t("filterNaa"), type: "boolean" },
      ]}
    />
  );
}
