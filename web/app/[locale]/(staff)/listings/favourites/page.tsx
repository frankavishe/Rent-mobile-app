import { getTranslations } from "next-intl/server";

import { FavouritesTable } from "@/components/listings/favourites-table";
import { getList } from "@/lib/api.server";
import type { Favourite } from "@/lib/types";

export default async function FavouritesPage({ searchParams }: PageProps<"/[locale]/listings/favourites">) {
  const t = await getTranslations("favourites");
  const data = await getList<Favourite>("listings/favourites/", await searchParams);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("title")}</h1>
      <FavouritesTable rows={data.results} count={data.count} />
    </div>
  );
}
