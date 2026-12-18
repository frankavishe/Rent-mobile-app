import { getTranslations } from "next-intl/server";

import { ListingsTable } from "@/components/listings/listings-table";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { getList } from "@/lib/api.server";
import type { ListingRow, Neighbourhood } from "@/lib/types";

export default async function ListingsPage({ searchParams }: PageProps<"/[locale]/listings">) {
  const t = await getTranslations("listings");
  const [data, hoods] = await Promise.all([
    getList<ListingRow>("listings/", await searchParams),
    getList<Neighbourhood>("listings/neighbourhoods/", { page_size: "100" }),
  ]);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">{t("title")}</h1>
        <Link href="/listings/new" className={buttonVariants()}>{t("new")}</Link>
      </div>
      <ListingsTable rows={data.results} count={data.count} neighbourhoods={hoods.results} />
    </div>
  );
}
