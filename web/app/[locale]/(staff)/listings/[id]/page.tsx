import { notFound } from "next/navigation";

import { ListingDetailView } from "@/components/listings/listing-detail";
import { getList, getOne } from "@/lib/api.server";
import type { ListingDetail, Neighbourhood } from "@/lib/types";

export default async function ListingPage({ params }: PageProps<"/[locale]/listings/[id]">) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const [listing, hoods] = await Promise.all([
    getOne<ListingDetail>(`listings/${id}/`),
    getList<Neighbourhood>("listings/neighbourhoods/", { page_size: "100" }),
  ]);
  return <ListingDetailView listing={listing} neighbourhoods={hoods.results} />;
}
