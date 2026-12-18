"use client";

import { useLocale, useTranslations } from "next-intl";

import { ActionBar } from "@/components/action-bar";
import { HistoryPanel } from "@/components/history-panel";
import { MapPin } from "@/components/map-pin";
import { StatusChip } from "@/components/status-chip";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Link } from "@/i18n/navigation";
import { formatDateTime } from "@/lib/time";
import type { LandlordRequest } from "@/lib/types";

import { AssignDialog } from "./assign-dialog";

export function RequestDetailView({ request }: { request: LandlordRequest }) {
  const t = useTranslations("scouting");
  const tl = useTranslations("listings");
  const locale = useLocale();
  const canAssign = request.allowed_actions.includes("assign");
  const rows: [string, React.ReactNode][] = [
    [t("requester"), `${request.requester.full_name} · ${request.requester.phone}`],
    [t("colContact"), request.contact_phone],
    [t("colType"), request.listing_type ? tl(`type_${request.listing_type}`) : "—"],
    [t("note"), request.note || "—"],
    [t("colScout"), request.assigned_scout ? `${request.assigned_scout.full_name}${request.assigned_at ? ` · ${formatDateTime(request.assigned_at, locale)}` : ""}` : "—"],
    [t("colCreated"), formatDateTime(request.created_at, locale)],
  ];
  if (request.rejection_reason) rows.push([t("rejectionReason"), request.rejection_reason]);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold">{t("requestTitle", { id: request.id })}</h1>
          <StatusChip status={request.status} />
          {request.closed && <StatusChip status="closed" />}
          {request.possible_duplicate && <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">{t("duplicate")}</span>}
        </div>
        <p className="text-sm text-muted-foreground">{t("privateNote")}</p>
        <div className="flex flex-wrap gap-2">
          {canAssign && <AssignDialog request={request} />}
          <ActionBar
            allowed={request.allowed_actions}
            items={[{
              key: "close_rejected",
              label: t("action_close_rejected"),
              description: t("confirm_close_rejected"),
              path: `scouting/requests/${request.id}/close-rejected/`,
              require: "reason",
              destructive: true,
              successMessage: t("done_close_rejected"),
            }]}
          />
          {request.visit_id && (
            <Link href={`/scouting/visits/${request.visit_id}`} className="self-center text-sm underline">{t("openVisit")}</Link>
          )}
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>{t("detailsTitle")}</CardTitle></CardHeader>
          <CardContent>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              {rows.map(([label, value]) => (
                <div key={label} className="contents">
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="min-w-0 break-words">{value}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{t("pin")}</CardTitle></CardHeader>
          <CardContent>
            <MapPin markers={[{ position: request.pin, label: t("pin"), color: "#16a34a" }]} />
            <p className="mt-2 font-mono text-xs text-muted-foreground">{request.pin.lat}, {request.pin.lng}</p>
          </CardContent>
        </Card>
      </div>
      <section className="flex flex-col gap-2">
        <h2 className="font-semibold">{t("history")}</h2>
        <HistoryPanel objectType="scouting.landlordrequest" objectId={request.id} />
      </section>
    </div>
  );
}
