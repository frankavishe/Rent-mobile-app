import { getTranslations } from "next-intl/server";

import { NeighbourhoodsEditor } from "@/components/listings/neighbourhoods-editor";
import { getList } from "@/lib/api.server";
import type { Neighbourhood } from "@/lib/types";

export default async function NeighbourhoodsPage() {
  const t = await getTranslations("neighbourhoods");
  const data = await getList<Neighbourhood>("listings/neighbourhoods/", { page_size: "100" });
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("title")}</h1>
      <NeighbourhoodsEditor rows={data.results} />
    </div>
  );
}
