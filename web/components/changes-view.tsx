"use client";

import { useTranslations } from "next-intl";

function show(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

/** `{field: [old, new]}` (or `"changed"` for masked fields) as a small diff list. */
export function ChangesView({ changes }: { changes: Record<string, unknown> }) {
  const t = useTranslations("history");
  const entries = Object.entries(changes ?? {});
  if (entries.length === 0) return null;
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs" data-testid="changes">
      {entries.map(([field, pair]) => (
        <div key={field} className="contents">
          <dt className="font-medium">{field}</dt>
          <dd className="break-all">
            {Array.isArray(pair) && pair.length === 2 ? (
              <>
                <span className="text-muted-foreground line-through">{show(pair[0])}</span> → <span>{show(pair[1])}</span>
              </>
            ) : (
              <span className="italic">{pair === "changed" ? t("changed") : show(pair)}</span>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
