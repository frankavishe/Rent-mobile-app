"use client";

import { useLocale, useTranslations } from "next-intl";

import { type Column, DataTable } from "@/components/data-table";
import { StatusChip } from "@/components/status-chip";
import { formatDateTime } from "@/lib/time";
import type { LandlordRequest, PersonRow } from "@/lib/types";

import { REQUEST_STATUSES } from "./options";

export function RequestsTable({ rows, count, scouts }: { rows: LandlordRequest[]; count: number; scouts: PersonRow[] }) {
  const t = useTranslations("scouting");
  const tl = useTranslations("listings");
  const ts = useTranslations("status");
  const locale = useLocale();
  const columns: Column<LandlordRequest>[] = [
    { id: "id", header: t("colRequest"), cell: (r) => `#${r.id}` },
    { id: "contact", header: t("colContact"), cell: (r) => r.contact_phone },
    { id: "type", header: t("colType"), cell: (r) => (r.listing_type ? tl(`type_${r.listing_type}`) : "—") },
    { id: "status", header: t("colStatus"), cell: (r) => <StatusChip status={r.closed && r.status !== "rejected" ? "rejected" : r.status} /> },
    { id: "scout", header: t("colScout"), cell: (r) => r.assigned_scout?.full_name ?? "—" },
    {
      id: "duplicate",
      header: t("colDuplicate"),
      cell: (r) => (r.possible_duplicate ? <span className="font-semibold text-amber-700">{t("duplicate")}</span> : ""),
    },
    { id: "created", header: t("colCreated"), cell: (r) => formatDateTime(r.created_at, locale) },
  ];
  return (
    <DataTable
      rows={rows}
      count={count}
      columns={columns}
      rowId={(r) => r.id}
      rowHref={(r) => `/scouting/requests/${r.id}`}
      filters={[
        { key: "status", label: t("filterStatus"), type: "select", options: REQUEST_STATUSES.map((s) => ({ value: s, label: ts(s) })) },
        { key: "assigned_scout", label: t("filterScout"), type: "select", options: scouts.map((s) => ({ value: String(s.id), label: s.full_name || s.phone })) },
        { key: "possible_duplicate", label: t("filterDuplicate"), type: "boolean" },
      ]}
    />
  );
}
