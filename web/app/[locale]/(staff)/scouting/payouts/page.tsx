import { getTranslations } from "next-intl/server";

import { PayoutsTable } from "@/components/scouting/payouts-table";
import { getList } from "@/lib/api.server";
import type { PersonRow, ScoutPayout } from "@/lib/types";

export default async function ScoutPayoutsPage({ searchParams }: PageProps<"/[locale]/scouting/payouts">) {
  const t = await getTranslations("scouting");
  const [data, scouts] = await Promise.all([
    getList<ScoutPayout>("scouting/payouts/", await searchParams),
    getList<PersonRow>("people/users/", { role: "scout", page_size: "100" }),
  ]);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("payoutsTitle")}</h1>
      <PayoutsTable rows={data.results} count={data.count} scouts={scouts.results} />
    </div>
  );
}
