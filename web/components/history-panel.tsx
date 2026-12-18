"use client";

import { useQuery } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";

import { staffFetch } from "@/lib/api.client";
import { formatDateTime } from "@/lib/time";
import type { Paged, StaffAction } from "@/lib/types";

import { ChangesView } from "./changes-view";

export function historyKey(objectType: string, objectId: string | number) {
  return ["audit", objectType, String(objectId)];
}

export function HistoryPanel({ objectType, objectId }: { objectType: string; objectId: string | number }) {
  const t = useTranslations("history");
  const tc = useTranslations("common");
  const locale = useLocale();
  const query = useQuery({
    queryKey: historyKey(objectType, objectId),
    queryFn: () =>
      staffFetch<Paged<StaffAction>>(
        `audit/?object_type=${encodeURIComponent(objectType)}&object_id=${encodeURIComponent(String(objectId))}&page_size=50`,
      ),
  });
  if (query.isLoading) return <p className="text-sm text-muted-foreground">{tc("loading")}</p>;
  if (query.isError) return <p className="text-sm text-destructive">{tc("retry")}</p>;
  const rows = query.data?.results ?? [];
  if (rows.length === 0) return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  return (
    <ol className="flex flex-col gap-3" data-testid="history">
      {rows.map((row) => (
        <li key={row.id} className="rounded-md border bg-background p-3">
          <div className="flex flex-wrap items-baseline gap-x-2 text-sm">
            <span className="font-medium">{row.action}</span>
            <span className="text-muted-foreground">{t("by", { name: row.actor.full_name })}</span>
            <span className="ml-auto text-xs text-muted-foreground">{formatDateTime(row.created_at, locale)}</span>
          </div>
          {row.reason && <p className="mt-1 text-sm">“{row.reason}”</p>}
          <div className="mt-2">
            <ChangesView changes={row.changes} />
          </div>
        </li>
      ))}
    </ol>
  );
}
