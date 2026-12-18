"use client";

import { Trash2Icon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type ActionResponse, StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import type { BlockedDate, ListingDetail } from "@/lib/types";

export function BlockedDatesEditor({ listingId, dates }: { listingId: number; dates: BlockedDate[] }) {
  const t = useTranslations("blocked");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const [rows, setRows] = useState<BlockedDate[]>(dates);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const result = await staffFetch<ActionResponse<ListingDetail>>(`listings/${listingId}/blocked-dates/`, {
        method: "PUT",
        json: { dates: rows.filter((r) => r.date).map(({ date, note }) => ({ date, note })) },
      });
      setWarnings(result.warnings ?? []);
      toast.success(tc("saved"));
      router.refresh();
    } catch (err) {
      if (err instanceof StaffApiError && err.status === 400) setError(Object.values(err.fieldErrors).flat()[0] ?? err.message);
      else handleStaffError(err, { t: te, tStatus: ts, refresh: () => router.refresh() });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-3" data-testid="blocked-dates-editor">
      <h2 className="font-medium">{t("title")}</h2>
      {rows.length === 0 && <p className="text-sm text-muted-foreground">{t("empty")}</p>}
      <ul className="flex flex-col gap-2">
        {rows.map((row, i) => (
          <li key={i} className="flex flex-wrap items-end gap-2">
            <label className="flex flex-col gap-1 text-xs">
              {t("date")}
              <Input aria-label={t("date")} type="date" value={row.date} onChange={(e) => setRows((r) => r.map((x, j) => (j === i ? { ...x, date: e.target.value } : x)))} />
            </label>
            <label className="flex flex-col gap-1 text-xs">
              {t("note")}
              <Input aria-label={t("note")} value={row.note} maxLength={200} onChange={(e) => setRows((r) => r.map((x, j) => (j === i ? { ...x, note: e.target.value } : x)))} />
            </label>
            <Button variant="ghost" size="icon" aria-label={tc("remove")} onClick={() => setRows((r) => r.filter((_, j) => j !== i))}>
              <Trash2Icon />
            </Button>
          </li>
        ))}
      </ul>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {warnings.length > 0 && (
        <div role="status" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm" data-testid="blocked-warnings">
          <p className="font-medium">{t("bookingsWarning")}</p>
          <ul className="list-disc pl-5">
            {warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </div>
      )}
      <div className="flex gap-2">
        <Button variant="outline" onClick={() => setRows((r) => [...r, { date: "", note: "" }])}>{t("add")}</Button>
        <Button onClick={() => void save()} disabled={saving}>{saving ? tc("saving") : tc("save")}</Button>
      </div>
    </div>
  );
}
