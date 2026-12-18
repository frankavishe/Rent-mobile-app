import { getTranslations } from "next-intl/server";

import { RequestsTable } from "@/components/scouting/requests-table";
import { getList } from "@/lib/api.server";
import type { LandlordRequest, PersonRow } from "@/lib/types";

export default async function RequestsPage({ searchParams }: PageProps<"/[locale]/scouting/requests">) {
  const t = await getTranslations("scouting");
  const [data, scouts] = await Promise.all([
    getList<LandlordRequest>("scouting/requests/", await searchParams),
    getList<PersonRow>("people/users/", { role: "scout", page_size: "100" }),
  ]);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("requestsTitle")}</h1>
      <RequestsTable rows={data.results} count={data.count} scouts={scouts.results} />
    </div>
  );
}
