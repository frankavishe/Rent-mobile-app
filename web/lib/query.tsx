"use client";

import { QueryClient, QueryClientProvider, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { type StaffFetchInit, StaffApiError, staffFetch } from "./api.client";

export function QueryProvider({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { staleTime: 10_000, retry: false, refetchOnWindowFocus: false } },
      }),
  );
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const SAVED_PREFIX = "dd_staff_form:";

/** Keep unsaved form values for `path` so they survive a sign-in round trip. */
export function saveFormValues(path: string, values: unknown): void {
  try {
    sessionStorage.setItem(SAVED_PREFIX + path, JSON.stringify(values));
  } catch {
    /* storage full or disabled */
  }
}

export function takeFormValues<T>(path: string): T | null {
  try {
    const raw = sessionStorage.getItem(SAVED_PREFIX + path);
    if (!raw) return null;
    sessionStorage.removeItem(SAVED_PREFIX + path);
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function loginPath(locale: string, next: string): string {
  return `/${locale}/login?next=${encodeURIComponent(next)}`;
}

type MutationOptions<TResult> = {
  method?: StaffFetchInit["method"];
  /** Query keys to refetch after success or after a 409. */
  invalidate?: unknown[][];
  onSuccess?: (result: TResult) => void;
  /** Form values to keep if the session ended (401). */
  formValues?: () => unknown;
};

/**
 * A staff mutation: on 409 it toasts the current status and refetches the object; on 401 it
 * saves the form values and goes to sign-in. Other errors are rethrown for the form to show.
 */
export function useStaffMutation<TBody = unknown, TResult = unknown>(
  path: string | ((body: TBody) => string),
  options: MutationOptions<TResult> = {},
) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const t = useTranslations("errors");
  const tStatus = useTranslations("status");
  return useMutation<TResult, StaffApiError, TBody>({
    mutationFn: (body: TBody) =>
      staffFetch<TResult>(typeof path === "function" ? path(body) : path, {
        method: options.method ?? "POST",
        json: body ?? {},
      }),
    onSuccess: (result) => {
      for (const key of options.invalidate ?? []) queryClient.invalidateQueries({ queryKey: key });
      router.refresh();
      options.onSuccess?.(result);
    },
    onError: (error) => {
      if (error.status === 401) {
        const here = window.location.pathname + window.location.search;
        if (options.formValues) saveFormValues(window.location.pathname, options.formValues());
        const locale = window.location.pathname.split("/")[1] || "en";
        window.location.assign(loginPath(locale, here));
        return;
      }
      if (error.status === 409) {
        const status = error.currentStatus;
        toast.error(
          status
            ? t("conflictWithStatus", { status: tStatus.has(status) ? tStatus(status) : status })
            : error.message,
        );
        for (const key of options.invalidate ?? []) queryClient.invalidateQueries({ queryKey: key });
        router.refresh();
      }
    },
  });
}
