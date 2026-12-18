"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { type ActionResponse, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";

import { ActionDialog, type RequireKind } from "./action-dialog";

export type ActionItem = {
  key: string;
  label: string;
  /** Shown in the confirm dialog. */
  description?: string;
  path: string;
  require?: RequireKind;
  destructive?: boolean;
  body?: Record<string, unknown>;
  successMessage?: string;
};

type Props = {
  items: ActionItem[];
  /** Keys the server allows now (the detail's `allowed_actions`); others are hidden. */
  allowed?: string[];
  onDone?: (result: ActionResponse<unknown>) => void;
};

export function ActionBar({ items, allowed, onDone }: Props) {
  const router = useRouter();
  const t = useTranslations("errors");
  const tStatus = useTranslations("status");
  const tc = useTranslations("common");
  const [current, setCurrent] = useState<ActionItem | null>(null);
  const visible = items.filter((item) => !allowed || allowed.includes(item.key));
  if (visible.length === 0) return null;

  async function run(item: ActionItem, extra: Record<string, string | undefined>) {
    try {
      const result = await staffFetch<ActionResponse<unknown>>(item.path, {
        method: "POST",
        json: { ...(item.body ?? {}), ...extra },
      });
      toast.success(item.successMessage ?? tc("saved"));
      for (const warning of result?.warnings ?? []) toast.warning(warning);
      router.refresh();
      onDone?.(result);
    } catch (error) {
      if (handleStaffError(error, { t, tStatus, refresh: () => router.refresh() })) return;
      throw error; // 400s: the dialog shows them
    }
  }

  return (
    <div className="flex flex-wrap gap-2" data-testid="action-bar">
      {visible.map((item) => (
        <Button
          key={item.key}
          variant={item.destructive ? "destructive" : "default"}
          onClick={() => setCurrent(item)}
          data-action={item.key}
        >
          {item.label}
        </Button>
      ))}
      {current && (
        <ActionDialog
          open={!!current}
          onOpenChange={(open) => !open && setCurrent(null)}
          title={current.label}
          description={current.description}
          require={current.require}
          destructive={current.destructive}
          onConfirm={(values) => run(current, values)}
        />
      )}
    </div>
  );
}
