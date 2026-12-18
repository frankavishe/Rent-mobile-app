"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const TONES: Record<string, string> = {
  draft: "bg-amber-100 text-amber-900",
  verified: "bg-emerald-100 text-emerald-900",
  active: "bg-emerald-100 text-emerald-900",
  rented: "bg-sky-100 text-sky-900",
  revoked: "bg-zinc-200 text-zinc-700",
  failed: "bg-red-100 text-red-900",
  refund_failed: "bg-red-100 text-red-900",
  pending: "bg-amber-100 text-amber-900",
};

export function StatusChip({ status, className }: { status: string; className?: string }) {
  const t = useTranslations("status");
  const label = t.has(status) ? t(status) : status.replaceAll("_", " ");
  return (
    <Badge variant="outline" className={cn("border-transparent", TONES[status] ?? "bg-muted", className)} data-status={status}>
      {label}
    </Badge>
  );
}
