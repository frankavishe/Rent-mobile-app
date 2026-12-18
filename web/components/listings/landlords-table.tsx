"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

import { type Column, DataTable } from "@/components/data-table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { Landlord } from "@/lib/types";

import { LandlordForm } from "./landlord-form";

export function LandlordsTable({ rows, count }: { rows: Landlord[]; count: number }) {
  const t = useTranslations("landlords");
  const [open, setOpen] = useState(false);
  const columns: Column<Landlord>[] = [
    { id: "name", header: t("colName"), cell: (r) => r.full_name },
    { id: "phone", header: t("colPhone"), cell: (r) => r.phone },
    { id: "caretaker", header: t("colCaretaker"), cell: (r) => (r.caretaker_phone ? `${r.caretaker_name || "—"} · ${r.caretaker_phone}` : "—") },
    { id: "listings", header: t("colListings"), cell: (r) => r.listing_count ?? 0, className: "text-right" },
    { id: "payout", header: t("colPayout"), cell: (r) => r.payout_account?.masked ?? "—" },
  ];
  return (
    <div className="flex flex-col gap-3">
      <div>
        <Button onClick={() => setOpen(true)}>{t("new")}</Button>
      </div>
      <DataTable rows={rows} count={count} columns={columns} rowId={(r) => r.id} rowHref={(r) => `/listings/landlords/${r.id}`} />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{t("new")}</DialogTitle>
          </DialogHeader>
          <LandlordForm />
        </DialogContent>
      </Dialog>
    </div>
  );
}
