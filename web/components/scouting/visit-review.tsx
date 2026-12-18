"use client";

import { useLocale, useTranslations } from "next-intl";

import { type ActionItem, ActionBar } from "@/components/action-bar";
import { HistoryPanel } from "@/components/history-panel";
import { MapPin } from "@/components/map-pin";
import { StatusChip } from "@/components/status-chip";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Link } from "@/i18n/navigation";
import { formatTsh } from "@/lib/money";
import { formatDateTime } from "@/lib/time";
import type { ScoutVisitDetail } from "@/lib/types";

import { slipPath } from "./options";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="contents">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  );
}

export function VisitReview({ visit }: { visit: ScoutVisitDetail }) {
  const t = useTranslations("scouting");
  const tl = useTranslations("listings");
  const tc = useTranslations("common");
  const locale = useLocale();
  const c = visit.checklist;
  const consent = visit.consent;

  const items: ActionItem[] = [
    {
      key: "approve",
      label: t("action_approve"),
      description: t("confirm_approve"),
      path: `scouting/visits/${visit.id}/approve/`,
      successMessage: t("done_approve"),
    },
    {
      key: "reject",
      label: t("action_reject"),
      description: t("confirm_reject"),
      path: `scouting/visits/${visit.id}/reject/`,
      require: "reason",
      destructive: true,
      successMessage: t("done_reject"),
    },
  ];
  if (consent) {
    items.push({
      key: "confirm_consent",
      label: t("action_confirm_consent"),
      description: t("confirm_confirm_consent"),
      path: `scouting/consents/${consent.consent_id}/confirm/`,
      successMessage: t("done_confirm_consent"),
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold">{c.title}</h1>
          <StatusChip status={visit.status} />
        </div>
        <p className="text-sm text-muted-foreground">
          {t("visitBy", { name: visit.scout.full_name, date: formatDateTime(visit.received_at, locale) })} ·{" "}
          <Link href={`/scouting/requests/${visit.request_id}`} className="underline">{t("requestTitle", { id: visit.request_id })}</Link> ·{" "}
          <Link href={`/listings/${visit.listing.id}`} className="underline">{t("openListing")}</Link>
        </p>
        {visit.rejection_reason && (
          <p className="rounded-md border border-red-200 bg-red-50 p-2 text-sm">{t("rejectedBecause", { reason: visit.rejection_reason })}</p>
        )}
        {visit.reviewed_by && visit.reviewed_at && (
          <p className="text-sm text-muted-foreground">{t("reviewedBy", { name: visit.reviewed_by.full_name, date: formatDateTime(visit.reviewed_at, locale) })}</p>
        )}
        <ActionBar items={items} allowed={visit.allowed_actions} />
        {visit.status === "submitted" && consent?.needs_confirmation && (
          <p className="text-sm text-amber-800">{t("confirmFirst")}</p>
        )}
      </div>

      <Card>
        <CardHeader><CardTitle>{t("mediaTitle")} ({visit.media.length})</CardTitle></CardHeader>
        <CardContent>
          {visit.media.length === 0 ? (
            <p className="text-sm text-muted-foreground">{tc("none")}</p>
          ) : (
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" data-testid="visit-media">
              {visit.media.map((m) => (
                <li key={m.id} className="overflow-hidden rounded-md border bg-muted">
                  {m.kind === "video" ? (
                    <video controls preload="none" poster={m.thumbnail_url ?? undefined} src={m.file_url ?? undefined} className="aspect-video w-full bg-black" />
                  ) : (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={m.thumbnail_url ?? m.file_url ?? ""} alt={t("photoAlt", { n: m.order + 1 })} className="aspect-video w-full object-cover" />
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>{t("locationTitle")}</CardTitle></CardHeader>
          <CardContent className="flex flex-col gap-3">
            <MapPin
              markers={[
                { position: visit.pin, label: t("pin"), color: "#16a34a" },
                { position: visit.capture_point, label: t("capturePoint"), color: "#dc2626" },
              ]}
            />
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span data-testid="distance">{t("distanceFromPin", { m: visit.distance_m })}</span>
              <span
                className={visit.location_mismatch ? "rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-900" : "rounded bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-900"}
                data-testid="mismatch"
              >
                {visit.location_mismatch ? t("mismatchBadge", { radius: visit.match_radius_m }) : t("matchBadge", { radius: visit.match_radius_m })}
              </span>
              {visit.is_mocked_location && <span className="rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-900">{t("mockedLocation")}</span>}
            </div>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
              <Row label={t("accuracy")}>{t("metres", { m: visit.capture_accuracy_m })}</Row>
              <Row label={t("capturedAt")}>{formatDateTime(visit.captured_at, locale)}</Row>
              {visit.mismatch_explanation && <Row label={t("explanation")}>{visit.mismatch_explanation}</Row>}
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>{t("checklistTitle")}</CardTitle></CardHeader>
          <CardContent>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm" data-testid="checklist">
              <Row label={tl("fieldLandlord")}>{c.landlord_name}</Row>
              <Row label={tl("fieldType")}>{tl(`type_${c.listing_type}`)}</Row>
              <Row label={tl("fieldNeighbourhood")}>{c.neighbourhood ?? "—"}</Row>
              <Row label={tl("fieldRent")}>{formatTsh(c.rent_tsh)}</Row>
              <Row label={tl("fieldAdvance")}>{c.advance_months}</Row>
              <Row label={tl("fieldLuku")}>{tl(`luku_${c.luku_meter}`)}</Row>
              <Row label={tl("fieldWater")}>{tl(`water_${c.water_source}`)}</Row>
              <Row label={tl("fieldTank")}>{c.water_tank ? tc("yes") : tc("no")}</Row>
              <Row label={tl("fieldAmenities")}>{c.amenities.length ? c.amenities.map((a) => tl(`amenity_${a}`)).join(", ") : "—"}</Row>
              <Row label={tl("fieldLandmark")}>{c.landmark || "—"}</Row>
              {c.description && <Row label={tl("fieldDescription")}>{c.description}</Row>}
            </dl>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>{t("consentTitle")}</CardTitle></CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm" data-testid="consent">
          {!consent ? (
            <p className="text-destructive">{t("noConsent")}</p>
          ) : (
            <>
              <p>
                {t(`consent_${consent.method}`)} · {t("collectedBy", { name: consent.collected_by?.full_name ?? "—", date: formatDateTime(consent.collected_at, locale) })}
              </p>
              {consent.method === "manual" && (
                <p className={consent.needs_confirmation ? "font-medium text-amber-800" : "text-emerald-800"}>
                  {consent.needs_confirmation
                    ? t("slipNotConfirmed")
                    : t("slipConfirmed", { name: consent.confirmed_by?.full_name ?? "—", date: consent.verified_at ? formatDateTime(consent.verified_at, locale) : "—" })}
                </p>
              )}
              {consent.slip_available && (
                <a href={slipPath(consent.consent_id)} target="_blank" rel="noreferrer" className="block max-w-md">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={slipPath(consent.consent_id)} alt={t("slipAlt")} className="max-h-96 rounded-md border object-contain" />
                </a>
              )}
            </>
          )}
        </CardContent>
      </Card>

      <section className="flex flex-col gap-2">
        <h2 className="font-semibold">{t("history")}</h2>
        <HistoryPanel objectType="scouting.scoutvisit" objectId={visit.id} />
      </section>
    </div>
  );
}
