import { getTranslations } from "next-intl/server";

import { DashboardCards } from "@/components/dashboard-cards";
import { getOne } from "@/lib/api.server";
import type { Dashboard } from "@/lib/types";

export default async function DashboardPage() {
  const t = await getTranslations("dashboard");
  const data = await getOne<Dashboard>("dashboard/");
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>
      <DashboardCards data={data} />
    </div>
  );
}
