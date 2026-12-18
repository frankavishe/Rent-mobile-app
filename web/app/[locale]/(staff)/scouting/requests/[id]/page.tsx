import { notFound } from "next/navigation";

import { RequestDetailView } from "@/components/scouting/request-detail";
import { getOne } from "@/lib/api.server";
import type { LandlordRequest } from "@/lib/types";

export default async function RequestPage({ params }: PageProps<"/[locale]/scouting/requests/[id]">) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  return <RequestDetailView request={await getOne<LandlordRequest>(`scouting/requests/${id}/`)} />;
}
