import { getTranslations } from "next-intl/server";

import { AuditTable } from "@/components/audit-table";
import { getList } from "@/lib/api.server";
import type { StaffAction } from "@/lib/types";

export default async function AuditPage({ searchParams }: PageProps<"/[locale]/audit">) {
  const t = await getTranslations("audit");
  const data = await getList<StaffAction>("audit/", await searchParams);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("title")}</h1>
      <AuditTable rows={data.results} count={data.count} />
    </div>
  );
}
