import { getTranslations } from "next-intl/server";

import { VisitsTable } from "@/components/scouting/visits-table";
import { getList } from "@/lib/api.server";
import type { PersonRow, ScoutVisitRow } from "@/lib/types";

export default async function VisitsPage({ searchParams }: PageProps<"/[locale]/scouting/visits">) {
  const t = await getTranslations("scouting");
  const [data, scouts] = await Promise.all([
    getList<ScoutVisitRow>("scouting/visits/", await searchParams),
    getList<PersonRow>("people/users/", { role: "scout", page_size: "100" }),
  ]);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("visitsTitle")}</h1>
      <VisitsTable rows={data.results} count={data.count} scouts={scouts.results} />
    </div>
  );
}
