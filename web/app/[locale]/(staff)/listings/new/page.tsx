import { getTranslations } from "next-intl/server";

import { ListingForm } from "@/components/listings/listing-form";
import { getList } from "@/lib/api.server";
import type { Neighbourhood } from "@/lib/types";

export default async function NewListingPage() {
  const t = await getTranslations("listings");
  const hoods = await getList<Neighbourhood>("listings/neighbourhoods/", { page_size: "100" });
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{t("newTitle")}</h1>
      <ListingForm neighbourhoods={hoods.results} />
    </div>
  );
}
