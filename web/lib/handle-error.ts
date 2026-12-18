"use client";

import { toast } from "sonner";

import { StaffApiError } from "./api.client";
import { saveFormValues } from "./query";

type Translate = ((key: string, values?: Record<string, string | number>) => string) & {
  has?: (key: string) => boolean;
};

/**
 * Shared handling for a failed staff call: 401 → keep the form and sign in again; 409 → toast
 * the current status and refresh; anything else but a 400 → a toast. Returns false only for a
 * 400, which the caller shows next to its fields.
 */
export function handleStaffError(
  error: unknown,
  opts: { t: Translate; tStatus: Translate; refresh: () => void; formValues?: () => unknown },
): boolean {
  if (!(error instanceof StaffApiError)) {
    toast.error(opts.t("generic"));
    return true;
  }
  if (error.status === 401) {
    if (opts.formValues) saveFormValues(window.location.pathname, opts.formValues());
    const here = window.location.pathname + window.location.search;
    const locale = window.location.pathname.split("/")[1] || "en";
    window.location.assign(`/${locale}/login?next=${encodeURIComponent(here)}`);
    return true;
  }
  if (error.status === 409) {
    const status = error.currentStatus;
    const label = status && opts.tStatus.has?.(status) ? opts.tStatus(status) : status;
    toast.error(label ? opts.t("conflictWithStatus", { status: label }) : error.message);
    opts.refresh();
    return true;
  }
  if (error.status === 0) {
    toast.error(opts.t("network"));
    return true;
  }
  // 400s carry field errors for the form or dialog to show.
  if (error.status === 400) return false;
  toast.error(error.message || opts.t("generic"));
  return true;
}
