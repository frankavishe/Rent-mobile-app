"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Field, selectClass } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import { WALLETS } from "@/lib/listing-options";
import type { PayoutAccount } from "@/lib/types";

export function PayoutAccountForm({ landlordId, account }: { landlordId: number; account: PayoutAccount | null }) {
  const t = useTranslations("landlords");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const [v, setV] = useState({
    kind: account?.kind ?? "wallet",
    wallet_provider: account?.wallet_provider ?? "mpesa",
    wallet_phone: account?.wallet_phone ?? "",
    bank_name: account?.bank_name ?? "",
    account_name: account?.account_name ?? "",
    account_number: account?.account_number ?? "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = (patch: Partial<typeof v>) => setV((x) => ({ ...x, ...patch }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      await staffFetch(`listings/landlords/${landlordId}/payout-account/`, { method: "PUT", json: v });
      toast.success(tc("saved"));
      router.refresh();
    } catch (err) {
      if (err instanceof StaffApiError && err.status === 400) {
        setErrors(Object.fromEntries(Object.entries(err.fieldErrors).map(([k, m]) => [k, m[0]])));
      } else {
        handleStaffError(err, { t: te, tStatus: ts, refresh: () => router.refresh() });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3" noValidate data-testid="payout-form">
      {account ? <p className="text-sm">{account.masked}</p> : <p className="text-sm text-muted-foreground">{t("payoutNone")}</p>}
      <Field id="po-kind" label={t("payoutKind")}>
        <select id="po-kind" className={selectClass} value={v.kind} onChange={(e) => set({ kind: e.target.value as "wallet" | "bank" })}>
          <option value="wallet">{t("kind_wallet")}</option>
          <option value="bank">{t("kind_bank")}</option>
        </select>
      </Field>
      {v.kind === "wallet" ? (
        <>
          <Field id="po-provider" label={t("walletProvider")} error={errors.wallet_provider}>
            <select id="po-provider" className={selectClass} value={v.wallet_provider} onChange={(e) => set({ wallet_provider: e.target.value })}>
              {WALLETS.map((w) => <option key={w} value={w}>{t(`provider_${w}`)}</option>)}
            </select>
          </Field>
          <Field id="po-phone" label={t("walletPhone")} error={errors.wallet_phone}>
            <Input id="po-phone" type="tel" value={v.wallet_phone} onChange={(e) => set({ wallet_phone: e.target.value })} />
          </Field>
        </>
      ) : (
        <>
          <Field id="po-bank" label={t("bankName")} error={errors.bank_name}>
            <Input id="po-bank" value={v.bank_name} onChange={(e) => set({ bank_name: e.target.value })} />
          </Field>
          <Field id="po-acname" label={t("accountName")} error={errors.account_name}>
            <Input id="po-acname" value={v.account_name} onChange={(e) => set({ account_name: e.target.value })} />
          </Field>
          <Field id="po-acno" label={t("accountNumber")} error={errors.account_number}>
            <Input id="po-acno" value={v.account_number} onChange={(e) => set({ account_number: e.target.value })} />
          </Field>
        </>
      )}
      <div>
        <Button type="submit" disabled={saving}>{saving ? tc("saving") : t("savePayout")}</Button>
      </div>
    </form>
  );
}
