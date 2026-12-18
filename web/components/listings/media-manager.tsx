"use client";

import { ArrowDownIcon, ArrowUpIcon, Trash2Icon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { ActionDialog } from "@/components/action-dialog";
import { Field } from "@/components/form-field";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StaffApiError, staffFetch, staffUpload } from "@/lib/api.client";
import { handleStaffError } from "@/lib/handle-error";
import { PHOTO_EXTENSIONS, PHOTO_MAX_BYTES, PHOTO_TYPES, VIDEO_MAX_BYTES } from "@/lib/listing-options";
import type { Media } from "@/lib/types";

type Translate = (key: string, values?: Record<string, string | number>) => string;

function extension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
}

/** The server's rules, checked before uploading (backend/staff/serializers/listings.py). */
export function photoErrors(files: File[], t: Translate): string[] {
  const errors: string[] = [];
  for (const file of files) {
    if (!PHOTO_TYPES.includes(file.type) && !PHOTO_EXTENSIONS.includes(extension(file.name))) {
      errors.push(t("photoType", { name: file.name }));
    } else if (file.size > PHOTO_MAX_BYTES) {
      errors.push(t("photoSize", { name: file.name }));
    }
  }
  return errors;
}

export function videoErrors(video: File | null, poster: File | null, t: Translate): string[] {
  const errors: string[] = [];
  if (!video) return errors;
  if (extension(video.name) !== ".mp4") errors.push(t("videoType"));
  else if (video.size > VIDEO_MAX_BYTES) errors.push(t("videoSize"));
  if (!poster) errors.push(t("posterRequired"));
  else errors.push(...photoErrors([poster], t));
  return errors;
}

export function MediaManager({ listingId, media }: { listingId: number; media: Media[] }) {
  const t = useTranslations("media");
  const te = useTranslations("errors");
  const ts = useTranslations("status");
  const router = useRouter();
  const [progress, setProgress] = useState<number | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [video, setVideo] = useState<File | null>(null);
  const [poster, setPoster] = useState<File | null>(null);
  const [removing, setRemoving] = useState<Media | null>(null);
  const items = [...media].sort((a, b) => a.order - b.order || a.id - b.id);
  const refresh = () => router.refresh();

  function fail(error: unknown) {
    if (error instanceof StaffApiError && error.status === 400) {
      const messages = Object.values(error.fieldErrors).flat();
      setErrors(messages.length ? messages : [error.message]);
      return;
    }
    handleStaffError(error, { t: te, tStatus: ts, refresh });
  }

  async function upload(form: FormData) {
    setProgress(0);
    try {
      await staffUpload(`listings/${listingId}/media/`, form, setProgress);
    } finally {
      setProgress(null);
    }
  }

  async function addPhotos(files: File[]) {
    const problems = photoErrors(files, t);
    setErrors(problems);
    if (problems.length || files.length === 0) return;
    try {
      for (const file of files) {
        const form = new FormData();
        form.append("kind", "photo");
        form.append("file", file);
        await upload(form);
      }
      toast.success(t("uploaded"));
      refresh();
    } catch (error) {
      fail(error);
    }
  }

  async function addVideo() {
    const problems = videoErrors(video, poster, t);
    setErrors(problems);
    if (problems.length || !video || !poster) return;
    const form = new FormData();
    form.append("kind", "video");
    form.append("file", video);
    form.append("thumbnail", poster);
    try {
      await upload(form);
      setVideo(null);
      setPoster(null);
      toast.success(t("uploaded"));
      refresh();
    } catch (error) {
      fail(error);
    }
  }

  async function move(index: number, delta: -1 | 1) {
    const other = index + delta;
    if (other < 0 || other >= items.length) return;
    // Give every item its position, then swap the two: orders stay distinct.
    const orders = items.map((_, i) => i);
    [orders[index], orders[other]] = [orders[other], orders[index]];
    try {
      for (const [i, item] of items.entries()) {
        if (item.order !== orders[i]) {
          await staffFetch(`listings/${listingId}/media/${item.id}/`, { method: "PATCH", json: { order: orders[i] } });
        }
      }
      refresh();
    } catch (error) {
      fail(error);
    }
  }

  return (
    <div className="flex flex-col gap-4" data-testid="media-manager">
      {items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {items.map((item, i) => (
            <li key={item.id} className="flex flex-col gap-1 rounded-md border bg-background p-2" data-media-id={item.id}>
              {item.thumbnail_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={item.thumbnail_url} alt="" className="aspect-video w-full rounded object-cover" loading="lazy" />
              ) : (
                <div className="aspect-video w-full rounded bg-muted" />
              )}
              <div className="flex items-center gap-1">
                <Badge variant="outline">{item.kind === "video" ? t("kindVideo") : t("kindPhoto")}</Badge>
                <span className="ml-auto" />
                <Button variant="ghost" size="icon-sm" aria-label={t("moveUp")} disabled={i === 0} onClick={() => void move(i, -1)}>
                  <ArrowUpIcon />
                </Button>
                <Button variant="ghost" size="icon-sm" aria-label={t("moveDown")} disabled={i === items.length - 1} onClick={() => void move(i, 1)}>
                  <ArrowDownIcon />
                </Button>
                <Button variant="ghost" size="icon-sm" aria-label={t("confirmDelete")} onClick={() => setRemoving(item)}>
                  <Trash2Icon />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {progress !== null && <p className="text-sm" role="status">{t("uploading", { pct: progress })}</p>}
      {errors.length > 0 && (
        <ul role="alert" className="text-sm text-destructive">
          {errors.map((e) => <li key={e}>{e}</li>)}
        </ul>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="flex flex-col gap-2 rounded-md border bg-background p-3">
          <Field id="photos" label={t("addPhotos")} hint={t("photoRules")}>
            <Input
              id="photos"
              type="file"
              multiple
              accept="image/jpeg,image/png,image/webp"
              disabled={progress !== null}
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                e.target.value = "";
                void addPhotos(files);
              }}
            />
          </Field>
        </div>
        <div className="flex flex-col gap-2 rounded-md border bg-background p-3">
          <p className="text-sm font-medium">{t("addVideo")}</p>
          <p className="text-xs text-muted-foreground">{t("videoRules")}</p>
          <Field id="video" label={t("videoFile")}>
            <Input id="video" type="file" accept="video/mp4" onChange={(e) => setVideo(e.target.files?.[0] ?? null)} />
          </Field>
          <Field id="poster" label={t("posterFile")}>
            <Input id="poster" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setPoster(e.target.files?.[0] ?? null)} />
          </Field>
          <div>
            <Button type="button" onClick={() => void addVideo()} disabled={!video || progress !== null}>
              {t("upload")}
            </Button>
          </div>
        </div>
      </div>

      {removing && (
        <ActionDialog
          open={!!removing}
          onOpenChange={(open) => !open && setRemoving(null)}
          title={t("confirmDelete")}
          destructive
          onConfirm={async () => {
            try {
              await staffFetch(`listings/${listingId}/media/${removing.id}/`, { method: "DELETE" });
              toast.success(t("removed"));
              refresh();
            } catch (error) {
              if (error instanceof StaffApiError && error.status === 400) throw error;
              fail(error);
            }
          }}
        />
      )}
    </div>
  );
}
