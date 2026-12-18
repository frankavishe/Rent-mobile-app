"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Field } from "@/components/form-field";
import { DAR_CENTER, MapPin } from "@/components/map-pin";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import type { Neighbourhood } from "@/lib/types";

type Draft = Omit<Neighbourhood, "id" | "listing_count"> & { id?: number };

const EMPTY: Draft = { name: "", slug: "", ward: "", district: "", center: DAR_CENTER };

function NeighbourhoodForm({ initial, onDone }: { initial: Draft; onDone: () => void }) {
  const t = useTranslations("neighbourhoods");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const [v, setV] = useState<Draft>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const set = (patch: Partial<Draft>) => setV((x) => ({ ...x, ...patch }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const body = { name: v.name, slug: v.slug, ward: v.ward, district: v.district, center: v.center };
      if (v.id) await staffFetch(`listings/neighbourhoods/${v.id}/`, { method: "PATCH", json: body });
      else await staffFetch("listings/neighbourhoods/", { method: "POST", json: body });
      toast.success(tc("saved"));
      router.refresh();
      onDone();
    } catch (err) {
      if (err instanceof StaffApiError && err.status === 400) {
        setErrors(Object.fromEntries(Object.entries(err.fieldErrors).map(([k, m]) => [k, m[0]])));
      } else {
        handleStaffError(err, { t: te, tStatus: ts, refresh: () => router.refresh() });
      }
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-3 rounded-md border bg-background p-3 md:grid-cols-2" noValidate>
      <div className="flex flex-col gap-3">
        <Field id="nb-name" label={t("colName")} error={errors.name}>
          <Input id="nb-name" value={v.name} onChange={(e) => set({ name: e.target.value })} />
        </Field>
        <Field id="nb-slug" label={t("colSlug")} hint={t("slugHint")} error={errors.slug}>
          <Input id="nb-slug" value={v.slug} onChange={(e) => set({ slug: e.target.value })} />
        </Field>
        <Field id="nb-ward" label={t("colWard")} error={errors.ward}>
          <Input id="nb-ward" value={v.ward} onChange={(e) => set({ ward: e.target.value })} />
        </Field>
        <Field id="nb-district" label={t("colDistrict")} error={errors.district}>
          <Input id="nb-district" value={v.district} onChange={(e) => set({ district: e.target.value })} />
        </Field>
      </div>
      <Field id="nb-center" label={t("center")} hint={t("centerHint")} error={errors.center}>
        <MapPin value={v.center} onChange={(center) => set({ center })} height={240} />
      </Field>
      <div className="flex gap-2 md:col-span-2">
        <Button type="submit">{tc("save")}</Button>
        <Button type="button" variant="outline" onClick={onDone}>{tc("cancel")}</Button>
      </div>
    </form>
  );
}

export function NeighbourhoodsEditor({ rows }: { rows: Neighbourhood[] }) {
  const t = useTranslations("neighbourhoods");
  const tc = useTranslations("common");
  const [editing, setEditing] = useState<Draft | null>(null);
  return (
    <div className="flex flex-col gap-3">
      {editing ? (
        <NeighbourhoodForm initial={editing} onDone={() => setEditing(null)} />
      ) : (
        <div>
          <Button onClick={() => setEditing(EMPTY)}>{t("new")}</Button>
        </div>
      )}
      <div className="overflow-x-auto rounded-md border bg-background">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("colName")}</TableHead>
              <TableHead>{t("colWard")}</TableHead>
              <TableHead>{t("colDistrict")}</TableHead>
              <TableHead className="text-right">{t("colListings")}</TableHead>
              <TableHead />
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.id}>
                <TableCell className="font-medium">{row.name}</TableCell>
                <TableCell>{row.ward}</TableCell>
                <TableCell>{row.district}</TableCell>
                <TableCell className="text-right">{row.listing_count ?? 0}</TableCell>
                <TableCell>
                  <Button variant="outline" size="sm" onClick={() => setEditing(row)}>{tc("edit")}</Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
