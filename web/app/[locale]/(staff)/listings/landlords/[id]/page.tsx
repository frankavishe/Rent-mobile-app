import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { HistoryPanel } from "@/components/history-panel";
import { LandlordForm } from "@/components/listings/landlord-form";
import { ListingsTable } from "@/components/listings/listings-table";
import { PayoutAccountForm } from "@/components/listings/payout-account-form";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getList, getOne } from "@/lib/api.server";
import type { Landlord, ListingRow } from "@/lib/types";

export default async function LandlordPage({ params }: PageProps<"/[locale]/listings/landlords/[id]">) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const t = await getTranslations("landlords");
  const th = await getTranslations("history");
  const [landlord, listings] = await Promise.all([
    getOne<Landlord>(`listings/landlords/${id}/`),
    getList<ListingRow>("listings/", { landlord: id, page_size: "100" }),
  ]);
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">{landlord.full_name}</h1>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardContent className="pt-4">
            <LandlordForm key={JSON.stringify(landlord)} landlord={landlord} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("payoutTitle")}</CardTitle>
          </CardHeader>
          <CardContent>
            <PayoutAccountForm key={landlord.payout_account?.updated_at ?? "none"} landlordId={landlord.id} account={landlord.payout_account} />
          </CardContent>
        </Card>
      </div>
      <section className="flex flex-col gap-2">
        <h2 className="font-medium">{t("listingsTitle")}</h2>
        <ListingsTable rows={listings.results} count={listings.count} neighbourhoods={[]} plain />
      </section>
      <section className="flex flex-col gap-2">
        <h2 className="font-medium">{th("title")}</h2>
        <HistoryPanel objectType="listings.landlord" objectId={landlord.id} />
      </section>
    </div>
  );
}
