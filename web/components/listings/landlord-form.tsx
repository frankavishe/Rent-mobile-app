"use client";

import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Field, selectClass } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import type { Landlord } from "@/lib/types";

type Values = Pick<Landlord, "full_name" | "phone" | "channel" | "language" | "caretaker_name" | "caretaker_phone" | "caretaker_channel" | "caretaker_language" | "notes">;

const EMPTY: Values = {
  full_name: "", phone: "", channel: "sms", language: "sw", caretaker_name: "", caretaker_phone: "", caretaker_channel: "sms", caretaker_language: "sw", notes: "",
};

export function LandlordForm({ landlord, onCreated }: { landlord?: Landlord; onCreated?: (l: Landlord) => void }) {
  const t = useTranslations("landlords");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const locale = useLocale();
  const [values, setValues] = useState<Values>(landlord ? { ...EMPTY, ...landlord } : EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (patch: Partial<Values>) => setValues((v) => ({ ...v, ...patch }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const missing: Record<string, string> = {};
    if (!values.full_name.trim()) missing.full_name = tc("required");
    if (!values.phone.trim()) missing.phone = tc("required");
    setErrors(missing);
    if (Object.keys(missing).length) return;
    setSaving(true);
    try {
      const body = Object.fromEntries(Object.entries(values).filter(([k]) => k in EMPTY));
      if (landlord) {
        await staffFetch(`listings/landlords/${landlord.id}/`, { method: "PATCH", json: body });
        toast.success(tc("saved"));
        router.refresh();
      } else {
        const created = await staffFetch<Landlord>("listings/landlords/", { method: "POST", json: body });
        toast.success(t("created"));
        if (onCreated) onCreated(created);
        else router.push(`/${locale}/listings/landlords/${created.id}`);
      }
    } catch (err) {
      if (err instanceof StaffApiError && err.status === 400) {
        setErrors(Object.fromEntries(Object.entries(err.fieldErrors).map(([k, v]) => [k, v[0]])));
      } else {
        handleStaffError(err, { t: te, tStatus: ts, refresh: () => router.refresh() });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2" noValidate data-testid="landlord-form">
      <Field id="ll-name" label={t("fieldName")} error={errors.full_name}>
        <Input id="ll-name" value={values.full_name} onChange={(e) => set({ full_name: e.target.value })} />
      </Field>
      <Field id="ll-phone" label={t("fieldPhone")} error={errors.phone}>
        <Input id="ll-phone" type="tel" value={values.phone} onChange={(e) => set({ phone: e.target.value })} />
      </Field>
      <Field id="ll-channel" label={t("fieldChannel")}>
        <select id="ll-channel" className={selectClass} value={values.channel} onChange={(e) => set({ channel: e.target.value as Values["channel"] })}>
          <option value="sms">{t("channel_sms")}</option>
          <option value="whatsapp">{t("channel_whatsapp")}</option>
        </select>
      </Field>
      <Field id="ll-language" label={t("fieldLanguage")}>
        <select id="ll-language" className={selectClass} value={values.language} onChange={(e) => set({ language: e.target.value as Values["language"] })}>
          <option value="sw">{t("language_sw")}</option>
          <option value="en">{t("language_en")}</option>
        </select>
      </Field>
      <Field id="ll-ct-name" label={t("fieldCaretakerName")}>
        <Input id="ll-ct-name" value={values.caretaker_name} onChange={(e) => set({ caretaker_name: e.target.value })} />
      </Field>
      <Field id="ll-ct-phone" label={t("fieldCaretakerPhone")} hint={t("caretakerHint")} error={errors.caretaker_phone}>
        <Input id="ll-ct-phone" type="tel" value={values.caretaker_phone} onChange={(e) => set({ caretaker_phone: e.target.value })} />
      </Field>
      <Field id="ll-ct-channel" label={t("fieldCaretakerChannel")}>
        <select id="ll-ct-channel" className={selectClass} value={values.caretaker_channel} onChange={(e) => set({ caretaker_channel: e.target.value as Values["channel"] })}>
          <option value="sms">{t("channel_sms")}</option>
          <option value="whatsapp">{t("channel_whatsapp")}</option>
        </select>
      </Field>
      <Field id="ll-ct-language" label={t("fieldCaretakerLanguage")}>
        <select id="ll-ct-language" className={selectClass} value={values.caretaker_language} onChange={(e) => set({ caretaker_language: e.target.value as Values["language"] })}>
          <option value="sw">{t("language_sw")}</option>
          <option value="en">{t("language_en")}</option>
        </select>
      </Field>
      <div className="sm:col-span-2">
        <Field id="ll-notes" label={t("fieldNotes")}>
          <Textarea id="ll-notes" value={values.notes} onChange={(e) => set({ notes: e.target.value })} />
        </Field>
      </div>
      <div className="sm:col-span-2">
        <Button type="submit" disabled={saving}>{saving ? tc("saving") : tc("save")}</Button>
      </div>
    </form>
  );
}
