"use client";

import { Trash2Icon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { selectClass } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import { WEEKDAYS } from "@/lib/listing-options";
import type { VisitingWindow } from "@/lib/types";

const hhmm = (time: string) => time.slice(0, 5);

export function WindowsEditor({ listingId, windows }: { listingId: number; windows: VisitingWindow[] }) {
  const t = useTranslations("windows");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const [rows, setRows] = useState<VisitingWindow[]>(windows.map((w) => ({ ...w, start_time: hhmm(w.start_time), end_time: hhmm(w.end_time) })));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = (i: number, patch: Partial<VisitingWindow>) => setRows((r) => r.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  async function save() {
    if (rows.some((r) => !r.start_time || !r.end_time || r.start_time >= r.end_time)) {
      setError(t("endAfterStart"));
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await staffFetch(`listings/${listingId}/windows/`, {
        method: "PUT",
        json: { windows: rows.map(({ weekday, start_time, end_time }) => ({ weekday, start_time, end_time })) },
      });
      toast.success(tc("saved"));
      router.refresh();
    } catch (err) {
      if (err instanceof StaffApiError && err.status === 400) {
        setError(err.fieldErrors.windows?.[0] ?? err.message);
      } else {
        handleStaffError(err, { t: te, tStatus: ts, refresh: () => router.refresh() });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-3" data-testid="windows-editor">
      <h2 className="font-medium">{t("title")}</h2>
      {rows.length === 0 && <p className="text-sm text-muted-foreground">{t("empty")}</p>}
      <ul className="flex flex-col gap-2">
        {rows.map((row, i) => (
          <li key={i} className="flex flex-wrap items-end gap-2">
            <label className="flex flex-col gap-1 text-xs">
              {t("weekday")}
              <select aria-label={t("weekday")} className={selectClass} value={row.weekday} onChange={(e) => set(i, { weekday: Number(e.target.value) })}>
                {WEEKDAYS.map((d) => <option key={d} value={d}>{t(`day${d}`)}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs">
              {t("start")}
              <Input aria-label={t("start")} type="time" value={row.start_time} onChange={(e) => set(i, { start_time: e.target.value })} />
            </label>
            <label className="flex flex-col gap-1 text-xs">
              {t("end")}
              <Input aria-label={t("end")} type="time" value={row.end_time} onChange={(e) => set(i, { end_time: e.target.value })} />
            </label>
            <Button variant="ghost" size="icon" aria-label={tc("remove")} onClick={() => setRows((r) => r.filter((_, j) => j !== i))}>
              <Trash2Icon />
            </Button>
          </li>
        ))}
      </ul>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <div className="flex gap-2">
        <Button variant="outline" onClick={() => setRows((r) => [...r, { weekday: 0, start_time: "09:00", end_time: "12:00" }])}>
          {t("add")}
        </Button>
        <Button onClick={() => void save()} disabled={saving}>{saving ? tc("saving") : tc("save")}</Button>
      </div>
    </div>
  );
}
