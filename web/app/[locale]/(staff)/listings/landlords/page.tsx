import { getTranslations } from "next-intl/server";

import { LandlordsTable } from "@/components/listings/landlords-table";
import { getList } from "@/lib/api.server";
import type { Landlord } from "@/lib/types";

export default async function LandlordsPage({ searchParams }: PageProps<"/[locale]/listings/landlords">) {
  const t = await getTranslations("landlords");
  const data = await getList<Landlord>("listings/landlords/", await searchParams);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("title")}</h1>
      <LandlordsTable rows={data.results} count={data.count} />
    </div>
  );
}
