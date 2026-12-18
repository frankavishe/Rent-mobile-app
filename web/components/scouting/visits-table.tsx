"use client";

import { useLocale, useTranslations } from "next-intl";

import { type Column, DataTable } from "@/components/data-table";
import { StatusChip } from "@/components/status-chip";
import { formatDateTime } from "@/lib/time";
import type { PersonRow, ScoutVisitRow } from "@/lib/types";

import { VISIT_STATUSES } from "./options";

export function VisitsTable({ rows, count, scouts }: { rows: ScoutVisitRow[]; count: number; scouts: PersonRow[] }) {
  const t = useTranslations("scouting");
  const ts = useTranslations("status");
  const locale = useLocale();
  const columns: Column<ScoutVisitRow>[] = [
    { id: "listing", header: t("colListing"), cell: (r) => r.listing.title },
    { id: "request", header: t("colRequest"), cell: (r) => `#${r.request_id}` },
    { id: "scout", header: t("colScout"), cell: (r) => r.scout.full_name },
    { id: "status", header: t("colStatus"), cell: (r) => <StatusChip status={r.status} /> },
    {
      id: "distance",
      header: t("colDistance"),
      className: "text-right",
      cell: (r) => (
        <span className={r.location_mismatch ? "font-semibold text-destructive" : undefined}>
          {t("metres", { m: r.distance_m })}
          {r.location_mismatch && ` · ${t("mismatch")}`}
        </span>
      ),
    },
    { id: "consent", header: t("colConsent"), cell: (r) => (r.consent_method ? t(`consent_${r.consent_method}`) : t("consent_none")) },
    { id: "received", header: t("colReceived"), cell: (r) => formatDateTime(r.received_at, locale) },
  ];
  return (
    <DataTable
      rows={rows}
      count={count}
      columns={columns}
      rowId={(r) => r.id}
      rowHref={(r) => `/scouting/visits/${r.id}`}
      filters={[
        { key: "status", label: t("filterStatus"), type: "select", options: VISIT_STATUSES.map((s) => ({ value: s, label: ts(s) })) },
        { key: "scout", label: t("filterScout"), type: "select", options: scouts.map((s) => ({ value: String(s.id), label: s.full_name || s.phone })) },
        { key: "mismatch", label: t("filterMismatch"), type: "boolean" },
      ]}
    />
  );
}
