"use client";

import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { ActionDialog } from "@/components/action-dialog";
import { type Column, DataTable } from "@/components/data-table";
import { StatusChip } from "@/components/status-chip";
import { Button } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import { formatTsh } from "@/lib/money";
import { formatDateTime } from "@/lib/time";
import type { PersonRow, ScoutPayout } from "@/lib/types";

import { PAYOUT_STATUSES } from "./options";

type MarkPaidResponse = { updated: ScoutPayout[]; skipped: number[] };

export function PayoutsTable({ rows, count, scouts }: { rows: ScoutPayout[]; count: number; scouts: PersonRow[] }) {
  const t = useTranslations("scouting");
  const ts = useTranslations("status");
  const te = useTranslations("errors");
  const locale = useLocale();
  const router = useRouter();
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [reverting, setReverting] = useState<ScoutPayout | null>(null);
  const pending = rows.filter((r) => r.status === "pending");
  const allSelected = pending.length > 0 && pending.every((r) => selected.has(r.id));

  function toggle(id: number) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function markPaid() {
    setBusy(true);
    try {
      const ids = rows.filter((r) => selected.has(r.id)).map((r) => r.id);
      const result = await staffFetch<MarkPaidResponse>("scouting/payouts/mark-paid/", { method: "POST", json: { ids } });
      toast.success(t("markedPaid", { count: result.updated.length }));
      if (result.skipped.length) toast.warning(t("skippedPaid", { count: result.skipped.length }));
      setSelected(new Set());
      router.refresh();
    } catch (error) {
      if (!handleStaffError(error, { t: te, tStatus: ts, refresh: () => router.refresh() })) {
        toast.error(error instanceof Error ? error.message : te("generic"));
      }
    } finally {
      setBusy(false);
    }
  }

  async function revert(payout: ScoutPayout, reason: string | undefined) {
    try {
      await staffFetch(`scouting/payouts/${payout.id}/revert/`, { method: "POST", json: { reason } });
      toast.success(t("done_revert"));
      router.refresh();
    } catch (error) {
      if (handleStaffError(error, { t: te, tStatus: ts, refresh: () => router.refresh() })) return;
      throw error; // 400: the dialog shows it
    }
  }

  const columns: Column<ScoutPayout>[] = [
    {
      id: "select",
      header: "",
      hideOnCard: false,
      cell: (r) =>
        r.status === "pending" ? (
          <input
            type="checkbox"
            className="size-4"
            aria-label={t("selectPayout", { id: r.id })}
            checked={selected.has(r.id)}
            onChange={() => toggle(r.id)}
          />
        ) : null,
    },
    { id: "scout", header: t("colScout"), cell: (r) => r.scout.full_name },
    { id: "listing", header: t("colListing"), cell: (r) => <Link href={`/listings/${r.listing.id}`} className="underline-offset-2 hover:underline">{r.listing.title}</Link> },
    { id: "amount", header: t("colAmount"), className: "text-right", cell: (r) => formatTsh(r.amount_tsh) },
    { id: "status", header: t("colStatus"), cell: (r) => <StatusChip status={r.status} /> },
    { id: "created", header: t("colCreated"), cell: (r) => formatDateTime(r.created_at, locale) },
    {
      id: "paid",
      header: t("colPaid"),
      cell: (r) => (r.paid_at ? `${formatDateTime(r.paid_at, locale)}${r.paid_by ? ` · ${r.paid_by.full_name}` : ""}` : r.reverted_reason ? t("revertedBecause", { reason: r.reverted_reason }) : "—"),
    },
    {
      id: "actions",
      header: "",
      cell: (r) =>
        r.status === "paid" ? (
          <Button size="sm" variant="outline" onClick={() => setReverting(r)} data-action="revert">{t("action_revert")}</Button>
        ) : null,
    },
  ];

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4"
            checked={allSelected}
            disabled={pending.length === 0}
            onChange={() => setSelected(allSelected ? new Set() : new Set(pending.map((r) => r.id)))}
          />
          {t("selectAllPending")}
        </label>
        <Button onClick={markPaid} disabled={selected.size === 0 || busy} data-action="mark_paid">
          {t("markPaidCount", { count: selected.size })}
        </Button>
      </div>
      <DataTable
        rows={rows}
        count={count}
        columns={columns}
        rowId={(r) => r.id}
        searchable
        filters={[
          { key: "status", label: t("filterStatus"), type: "select", options: PAYOUT_STATUSES.map((s) => ({ value: s, label: ts(s) })) },
          { key: "scout", label: t("filterScout"), type: "select", options: scouts.map((s) => ({ value: String(s.id), label: s.full_name || s.phone })) },
        ]}
      />
      {reverting && (
        <ActionDialog
          open
          onOpenChange={(open) => !open && setReverting(null)}
          title={t("action_revert")}
          description={t("confirm_revert", { amount: formatTsh(reverting.amount_tsh), name: reverting.scout.full_name })}
          require="reason"
          destructive
          onConfirm={(values) => revert(reverting, values.reason)}
        />
      )}
    </div>
  );
}
