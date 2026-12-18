"use client";

import { useLocale, useTranslations } from "next-intl";

import { formatDateTime } from "@/lib/time";
import type { StaffAction } from "@/lib/types";

import { ChangesView } from "./changes-view";
import { type Column, DataTable } from "./data-table";

/** Pages that exist for a record type (the link from an audit row). */
export function objectHref(row: Pick<StaffAction, "object_type" | "object_id">): string | null {
  switch (row.object_type) {
    case "listings.listing":
      return `/listings/${row.object_id}`;
    case "listings.landlord":
      return `/listings/landlords/${row.object_id}`;
    case "listings.neighborhood":
      return "/listings/neighbourhoods";
    default:
      return null;
  }
}

export function AuditTable({ rows, count }: { rows: StaffAction[]; count: number }) {
  const t = useTranslations("audit");
  const locale = useLocale();
  const columns: Column<StaffAction>[] = [
    { id: "when", header: t("colWhen"), cell: (r) => formatDateTime(r.created_at, locale) },
    { id: "actor", header: t("colActor"), cell: (r) => r.actor.full_name },
    { id: "action", header: t("colAction"), cell: (r) => <code className="text-xs">{r.action}</code> },
    {
      id: "object",
      header: t("colObject"),
      cell: (r) => {
        const href = objectHref(r);
        const label = `${r.object_repr} (${r.object_type} #${r.object_id})`;
        return href ? <a className="underline" href={`/${locale}${href}`}>{label}</a> : label;
      },
    },
    { id: "reason", header: t("colReason"), cell: (r) => r.reason || "—" },
    { id: "changes", header: t("colChanges"), cell: (r) => <ChangesView changes={r.changes} /> },
  ];
  return (
    <DataTable
      rows={rows}
      count={count}
      columns={columns}
      rowId={(r) => r.id}
      searchable={false}
      filters={[
        { key: "action", label: t("filterAction"), type: "text" },
        { key: "object_type", label: t("filterObjectType"), type: "text" },
        { key: "object_id", label: t("filterObjectId"), type: "text" },
      ]}
    />
  );
}
