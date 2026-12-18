import { notFound } from "next/navigation";

import { VisitReview } from "@/components/scouting/visit-review";
import { getOne } from "@/lib/api.server";
import type { ScoutVisitDetail } from "@/lib/types";

export default async function VisitPage({ params }: PageProps<"/[locale]/scouting/visits/[id]">) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  return <VisitReview visit={await getOne<ScoutVisitDetail>(`scouting/visits/${id}/`)} />;
}
