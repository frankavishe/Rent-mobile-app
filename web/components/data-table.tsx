"use client";

import { type RowData, createColumnHelper, tableFeatures, useTable } from "@tanstack/react-table";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Link } from "@/i18n/navigation";

export type Column<T> = {
  id: string;
  header: string;
  cell: (row: T) => React.ReactNode;
  className?: string;
  /** Hide this column in the phone card layout. */
  hideOnCard?: boolean;
};

export type FilterDef =
  | { key: string; label: string; type: "select"; options: { value: string; label: string }[] }
  | { key: string; label: string; type: "boolean" }
  | { key: string; label: string; type: "date" }
  | { key: string; label: string; type: "text" };

type Props<T> = {
  rows: T[];
  count: number;
  columns: Column<T>[];
  filters?: FilterDef[];
  searchable?: boolean;
  pageSize?: number;
  rowHref?: (row: T) => string;
  rowId: (row: T) => string | number;
  emptyText?: string;
};

const features = tableFeatures({});

/** A server-paged list: filters, search and page live in the URL (the server page refetches). */
export function DataTable<T extends RowData>({ rows, count, columns, filters = [], searchable = true, pageSize = 20, rowHref, rowId, emptyText }: Props<T>) {
  const t = useTranslations("common");
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [search, setSearch] = useState(params.get("search") ?? "");
  const page = Number(params.get("page") ?? "1") || 1;
  const pages = Math.max(1, Math.ceil(count / pageSize));

  const helper = createColumnHelper<typeof features, T>();
  const defs = useMemo(
    () =>
      helper.columns(
        columns.map((col) =>
          helper.display({ id: col.id, header: col.header, cell: ({ row }) => col.cell(row.original) }),
        ),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [columns],
  );
  const table = useTable({ features, columns: defs, data: rows, getRowId: (row) => String(rowId(row)) });

  function update(changes: Record<string, string | null>) {
    const next = new URLSearchParams(params.toString());
    for (const [key, value] of Object.entries(changes)) {
      if (value === null || value === "") next.delete(key);
      else next.set(key, value);
    }
    if (!("page" in changes)) next.delete("page");
    const query = next.toString();
    router.push(query ? `${pathname}?${query}` : pathname);
  }

  const colById = Object.fromEntries(columns.map((c) => [c.id, c]));

  return (
    <div className="flex flex-col gap-3">
      {(searchable || filters.length > 0) && (
        <div className="flex flex-wrap items-end gap-2" role="search">
          {searchable && (
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                update({ search });
              }}
            >
              <Input
                aria-label={t("search")}
                placeholder={t("searchPlaceholder")}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-56"
              />
              <Button type="submit" variant="outline">{t("search")}</Button>
            </form>
          )}
          {filters.map((filter) => (
            <label key={filter.key} className="flex flex-col gap-1 text-xs text-muted-foreground">
              {filter.label}
              {filter.type === "date" || filter.type === "text" ? (
                <Input
                  type={filter.type === "date" ? "date" : "text"}
                  aria-label={filter.label}
                  defaultValue={params.get(filter.key) ?? ""}
                  onBlur={(e) => update({ [filter.key]: e.target.value })}
                  className="h-8 w-40"
                />
              ) : (
                <select
                  aria-label={filter.label}
                  className="h-8 rounded-md border bg-background px-2 text-sm text-foreground"
                  value={params.get(filter.key) ?? ""}
                  onChange={(e) => update({ [filter.key]: e.target.value })}
                >
                  <option value="">{t("all")}</option>
                  {filter.type === "boolean" ? (
                    <>
                      <option value="true">{t("yes")}</option>
                      <option value="false">{t("no")}</option>
                    </>
                  ) : (
                    filter.options.map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))
                  )}
                </select>
              )}
            </label>
          ))}
        </div>
      )}

      <p className="text-sm text-muted-foreground" data-testid="result-count">{t("results", { count })}</p>

      {rows.length === 0 ? (
        <p className="rounded-md border bg-background p-6 text-center text-sm text-muted-foreground">{emptyText ?? t("empty")}</p>
      ) : (
        <>
          <div className="hidden overflow-x-auto rounded-md border bg-background md:block">
            <Table>
              <TableHeader>
                {table.getHeaderGroups().map((group) => (
                  <TableRow key={group.id}>
                    {group.headers.map((header) => (
                      <TableHead key={header.id} className={colById[header.id]?.className}>
                        {header.isPlaceholder ? null : <table.FlexRender header={header} />}
                      </TableHead>
                    ))}
                  </TableRow>
                ))}
              </TableHeader>
              <TableBody>
                {table.getRowModel().rows.map((row) => (
                  <TableRow key={row.id}>
                    {row.getAllCells().map((cell, i) => (
                      <TableCell key={cell.id} className={colById[cell.column.id]?.className}>
                        {i === 0 && rowHref ? (
                          <Link href={rowHref(row.original as T)} className="font-medium underline-offset-2 hover:underline">
                            <table.FlexRender cell={cell} />
                          </Link>
                        ) : (
                          <table.FlexRender cell={cell} />
                        )}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <ul className="flex flex-col gap-2 md:hidden" data-testid="cards">
            {rows.map((row) => (
              <li key={rowId(row)} className="rounded-md border bg-background p-3">
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                  {columns.filter((c) => !c.hideOnCard).map((col, i) => (
                    <div key={col.id} className="contents">
                      <dt className="text-muted-foreground">{col.header}</dt>
                      <dd className="min-w-0 break-words">
                        {i === 0 && rowHref ? (
                          <Link href={rowHref(row)} className="font-medium underline">{col.cell(row)}</Link>
                        ) : (
                          col.cell(row)
                        )}
                      </dd>
                    </div>
                  ))}
                </dl>
              </li>
            ))}
          </ul>
        </>
      )}

      {pages > 1 && (
        <nav className="flex items-center justify-between gap-2" aria-label="pagination">
          <Button variant="outline" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
            {t("previous")}
          </Button>
          <span className="text-sm">{t("pageOf", { page, pages })}</span>
          <Button variant="outline" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>
            {t("next")}
          </Button>
        </nav>
      )}
    </div>
  );
}
