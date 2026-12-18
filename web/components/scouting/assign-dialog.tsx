"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import type { LandlordRequest, Paged, PersonRow } from "@/lib/types";

/** Assign (or reassign) a scout: the list holds active users with the scout role only. */
export function AssignDialog({ request }: { request: LandlordRequest }) {
  const t = useTranslations("scouting");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const tStatus = useTranslations("status");
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [scout, setScout] = useState<string>(request.assigned_scout ? String(request.assigned_scout.id) : "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const scouts = useQuery({
    queryKey: ["people", "scouts"],
    queryFn: () => staffFetch<Paged<PersonRow>>("people/users/?role=scout&is_active=true&page_size=100"),
    enabled: open,
  });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!scout) {
      setError(t("chooseScout"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await staffFetch(`scouting/requests/${request.id}/assign/`, { method: "POST", json: { scout: Number(scout) } });
      toast.success(t("assigned"));
      setOpen(false);
      router.refresh();
    } catch (err) {
      if (handleStaffError(err, { t: te, tStatus, refresh: () => router.refresh() })) {
        setOpen(false);
      } else if (err instanceof StaffApiError) {
        setError(err.code === "not_scout" ? t("notScout") : err.message);
      } else {
        throw err;
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button onClick={() => setOpen(true)} data-action="assign">
        {request.assigned_scout ? t("reassign") : t("assign")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
            <DialogHeader>
              <DialogTitle>{t("assignTitle", { id: request.id })}</DialogTitle>
              <DialogDescription>{t("assignBody")}</DialogDescription>
            </DialogHeader>
            <div className="flex flex-col gap-2">
              <Label htmlFor="assign-scout">{t("scout")}</Label>
              <select
                id="assign-scout"
                className="h-9 rounded-md border bg-background px-2 text-sm"
                value={scout}
                onChange={(e) => setScout(e.target.value)}
                aria-invalid={!!error}
              >
                <option value="">{scouts.isLoading ? tc("loading") : t("chooseScout")}</option>
                {(scouts.data?.results ?? []).map((s) => (
                  <option key={s.id} value={s.id}>{s.full_name ? `${s.full_name} (${s.phone})` : s.phone}</option>
                ))}
              </select>
              {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>{tc("cancel")}</Button>
              <Button type="submit" disabled={busy}>{busy ? tc("saving") : t("assign")}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
