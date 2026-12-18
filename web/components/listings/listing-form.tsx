"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Field, selectClass } from "@/components/form-field";
import { MapPin } from "@/components/map-pin";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { StaffApiError, staffFetch } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import { AMENITIES, LISTING_TYPES, LUKU_METERS, RENT_MAX, RENT_MIN, WATER_SOURCES } from "@/lib/listing-options";
import { takeFormValues } from "@/lib/query";
import type { Landlord, LatLng, ListingDetail, Neighbourhood, Paged } from "@/lib/types";

type Translate = (key: string) => string;

export function listingSchema(t: Translate) {
  return z.object({
    title: z.string().trim().min(1, t("required")).max(120),
    description: z.string(),
    listing_type: z.string().min(1, t("required")),
    rent_tsh: z
      .string()
      .trim()
      .regex(/^\d+$/, t("rentInteger"))
      .refine((v) => Number(v) >= RENT_MIN && Number(v) <= RENT_MAX, t("rentRange")),
    advance_months: z
      .string()
      .regex(/^\d+$/, t("advanceRange"))
      .refine((v) => Number(v) >= 1 && Number(v) <= 12, t("advanceRange")),
    neighbourhood: z.string().min(1, t("required")),
    landlord: z.string().min(1, t("required")),
    landmark: z.string().max(160),
    amenities: z.array(z.string()),
    luku_meter: z.string(),
    water_source: z.string(),
    water_tank: z.boolean(),
    location: z.object({ lat: z.number(), lng: z.number() }).nullable().refine((v) => Boolean(v), t("locationRequired")),
  });
}

export type ListingFormValues = z.infer<ReturnType<typeof listingSchema>>;

export function toPayload(values: ListingFormValues) {
  return {
    ...values,
    rent_tsh: Number(values.rent_tsh),
    advance_months: Number(values.advance_months),
    neighbourhood: Number(values.neighbourhood),
    landlord: Number(values.landlord),
    location: values.location as LatLng,
  };
}

function initialValues(listing?: ListingDetail): ListingFormValues {
  return {
    title: listing?.title ?? "",
    description: listing?.description ?? "",
    listing_type: listing?.listing_type ?? "",
    rent_tsh: listing ? String(listing.rent_tsh) : "",
    advance_months: listing ? String(listing.advance_months) : "6",
    neighbourhood: listing ? String(listing.neighbourhood) : "",
    landlord: listing ? String(listing.landlord.id) : "",
    landmark: listing?.landmark ?? "",
    amenities: listing?.amenities ?? [],
    luku_meter: listing?.luku_meter ?? "own",
    water_source: listing?.water_source ?? "piped_inside",
    water_tank: listing?.water_tank ?? false,
    location: listing?.location ?? null,
  };
}

const SERVER_FIELDS: Record<string, keyof ListingFormValues> = {
  neighborhood: "neighbourhood",
};

function LandlordPicker({ value, initialName, onChange, error }: { value: string; initialName?: string; onChange: (id: string, name: string) => void; error?: string }) {
  const t = useTranslations("listings");
  const [search, setSearch] = useState("");
  const [name, setName] = useState(initialName ?? "");
  const query = useQuery({
    queryKey: ["landlords", "search", search],
    queryFn: () => staffFetch<Paged<Landlord>>(`listings/landlords/?search=${encodeURIComponent(search)}&page_size=20`),
  });
  return (
    <Field id="landlord" label={t("fieldLandlord")} error={error}>
      <Input
        id="landlord-search"
        aria-label={t("fieldLandlordSearch")}
        placeholder={t("fieldLandlordSearch")}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <select
        id="landlord"
        aria-invalid={!!error}
        className={selectClass}
        value={value}
        onChange={(e) => {
          const picked = query.data?.results.find((l) => String(l.id) === e.target.value);
          setName(picked?.full_name ?? "");
          onChange(e.target.value, picked?.full_name ?? "");
        }}
      >
        <option value="">{t("choose")}</option>
        {value && !query.data?.results.some((l) => String(l.id) === value) && <option value={value}>{name || `#${value}`}</option>}
        {query.data?.results.map((l) => (
          <option key={l.id} value={String(l.id)}>{l.full_name}</option>
        ))}
      </select>
    </Field>
  );
}

type Props = { neighbourhoods: Neighbourhood[]; listing?: ListingDetail };

export function ListingForm({ neighbourhoods, listing }: Props) {
  const t = useTranslations("listings");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const locale = useLocale();
  const router = useRouter();
  const form = useForm<ListingFormValues>({
    resolver: zodResolver(listingSchema((k) => (k === "required" ? tc("required") : t(k)))),
    defaultValues: initialValues(listing),
  });
  const errors = form.formState.errors;

  useEffect(() => {
    const saved = takeFormValues<ListingFormValues>(window.location.pathname);
    if (saved) form.reset(saved);
  }, [form]);

  async function submit(values: ListingFormValues) {
    const payload = toPayload(values);
    try {
      if (listing) {
        await staffFetch(`listings/${listing.id}/`, { method: "PATCH", json: payload });
        toast.success(tc("saved"));
        router.refresh();
      } else {
        const created = await staffFetch<ListingDetail>("listings/", { method: "POST", json: payload });
        toast.success(t("created"));
        router.push(`/${locale}/listings/${created.id}`);
      }
    } catch (error) {
      if (error instanceof StaffApiError && error.status === 400) {
        const entries = Object.entries(error.fieldErrors);
        for (const [field, messages] of entries) {
          const name = (SERVER_FIELDS[field] ?? field) as keyof ListingFormValues;
          if (name in values) form.setError(name, { message: messages[0] });
          else form.setError("root", { message: messages[0] });
        }
        if (entries.length === 0) form.setError("root", { message: error.message });
        return;
      }
      handleStaffError(error, { t: te, tStatus: ts, refresh: () => router.refresh(), formValues: () => form.getValues() });
    }
  }

  return (
    <form onSubmit={form.handleSubmit(submit)} className="grid gap-4 md:grid-cols-2" noValidate data-testid="listing-form">
      <div className="flex flex-col gap-4">
        <Field id="title" label={t("fieldTitle")} error={errors.title?.message}>
          <Input id="title" aria-invalid={!!errors.title} {...form.register("title")} />
        </Field>
        <Field id="description" label={t("fieldDescription")}>
          <Textarea id="description" rows={3} {...form.register("description")} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field id="listing_type" label={t("fieldType")} error={errors.listing_type?.message}>
            <select id="listing_type" className={selectClass} aria-invalid={!!errors.listing_type} {...form.register("listing_type")}>
              <option value="">{t("choose")}</option>
              {LISTING_TYPES.map((v) => <option key={v} value={v}>{t(`type_${v}`)}</option>)}
            </select>
          </Field>
          <Field id="neighbourhood" label={t("fieldNeighbourhood")} error={errors.neighbourhood?.message}>
            <select id="neighbourhood" className={selectClass} aria-invalid={!!errors.neighbourhood} {...form.register("neighbourhood")}>
              <option value="">{t("choose")}</option>
              {neighbourhoods.map((n) => <option key={n.id} value={String(n.id)}>{n.name}</option>)}
            </select>
          </Field>
          <Field id="rent_tsh" label={t("fieldRent")} error={errors.rent_tsh?.message}>
            <Input id="rent_tsh" inputMode="numeric" aria-invalid={!!errors.rent_tsh} {...form.register("rent_tsh")} />
          </Field>
          <Field id="advance_months" label={t("fieldAdvance")} error={errors.advance_months?.message}>
            <Input id="advance_months" inputMode="numeric" aria-invalid={!!errors.advance_months} {...form.register("advance_months")} />
          </Field>
        </div>
        <Controller
          control={form.control}
          name="landlord"
          render={({ field }) => (
            <LandlordPicker
              value={field.value}
              initialName={listing?.landlord.full_name}
              onChange={(id) => field.onChange(id)}
              error={errors.landlord?.message}
            />
          )}
        />
        <Field id="landmark" label={t("fieldLandmark")} error={errors.landmark?.message}>
          <Input id="landmark" {...form.register("landmark")} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field id="luku_meter" label={t("fieldLuku")}>
            <select id="luku_meter" className={selectClass} {...form.register("luku_meter")}>
              {LUKU_METERS.map((v) => <option key={v} value={v}>{t(`luku_${v}`)}</option>)}
            </select>
          </Field>
          <Field id="water_source" label={t("fieldWater")}>
            <select id="water_source" className={selectClass} {...form.register("water_source")}>
              {WATER_SOURCES.map((v) => <option key={v} value={v}>{t(`water_${v}`)}</option>)}
            </select>
          </Field>
        </div>
        <Controller
          control={form.control}
          name="water_tank"
          render={({ field }) => (
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={field.value} onCheckedChange={(v) => field.onChange(!!v)} />
              {t("fieldTank")}
            </label>
          )}
        />
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-sm font-medium">{t("fieldAmenities")}</legend>
          <Controller
            control={form.control}
            name="amenities"
            render={({ field }) => (
              <div className="grid grid-cols-2 gap-2">
                {AMENITIES.map((a) => (
                  <label key={a} className="flex items-center gap-2 text-sm">
                    <Checkbox
                      checked={field.value.includes(a)}
                      onCheckedChange={(on) =>
                        field.onChange(on ? [...field.value, a] : field.value.filter((x) => x !== a))
                      }
                    />
                    {t(`amenity_${a}`)}
                  </label>
                ))}
              </div>
            )}
          />
        </fieldset>
      </div>
      <div className="flex flex-col gap-2">
        <Controller
          control={form.control}
          name="location"
          render={({ field }) => (
            <Field id="location" label={t("fieldLocation")} hint={t("locationHint")} error={errors.location?.message}>
              <MapPin value={field.value} onChange={field.onChange} height={360} />
              {field.value && (
                <p className="text-xs text-muted-foreground" data-testid="pin-value">
                  {field.value.lat.toFixed(6)}, {field.value.lng.toFixed(6)}
                </p>
              )}
            </Field>
          )}
        />
        <p className="text-xs text-muted-foreground">{t("privateNote")}</p>
      </div>
      <div className="flex flex-col gap-2 md:col-span-2">
        {errors.root?.message && <p role="alert" className="text-sm text-destructive">{errors.root.message}</p>}
        <div>
          <Button type="submit" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? tc("saving") : listing ? tc("save") : t("createDraft")}
          </Button>
        </div>
      </div>
    </form>
  );
}
