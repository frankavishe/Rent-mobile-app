"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { StaffApiError } from "@/lib/api.client";

export type RequireKind = "reason" | "note" | "reference";

export const MAX_TEXT = 500;

export function textSchema(message: string) {
  return z.string().trim().min(1, message).max(MAX_TEXT, message);
}

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  require?: RequireKind;
  destructive?: boolean;
  confirmLabel?: string;
  /** Throw a StaffApiError to show the server's field errors in the dialog. */
  onConfirm: (values: Partial<Record<RequireKind, string>>) => Promise<void>;
};

export function ActionDialog({ open, onOpenChange, title, description, require, destructive, confirmLabel, onConfirm }: Props) {
  const t = useTranslations("common");
  const schema = z.object({
    text: require ? textSchema(t(`${require}Required`)) : z.string(),
  });
  const form = useForm<{ text: string }>({ resolver: zodResolver(schema), defaultValues: { text: "" } });

  useEffect(() => {
    if (!open) form.reset({ text: "" });
  }, [open, form]);

  async function submit(values: { text: string }) {
    try {
      await onConfirm(require ? { [require]: values.text.trim() } : {});
      onOpenChange(false);
    } catch (error) {
      if (error instanceof StaffApiError) {
        const field = require ? error.fieldErrors[require]?.[0] : undefined;
        if (field || error.code === "reason_required") {
          form.setError("text", { message: field ?? error.message });
          return;
        }
        form.setError("root", { message: error.message });
        return;
      }
      throw error;
    }
  }

  const error = form.formState.errors.text?.message;
  const rootError = form.formState.errors.root?.message;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form onSubmit={form.handleSubmit(submit)} className="flex flex-col gap-4" noValidate>
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            {description && <DialogDescription>{description}</DialogDescription>}
            {destructive && <p className="text-sm text-destructive">{t("destructive")}</p>}
          </DialogHeader>
          {require && (
            <div className="flex flex-col gap-2">
              <Label htmlFor="action-text">{t(require)}</Label>
              <Textarea
                id="action-text"
                placeholder={t(`${require}Placeholder`)}
                maxLength={MAX_TEXT + 1}
                aria-invalid={!!error}
                {...form.register("text")}
              />
              {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            </div>
          )}
          {rootError && <p role="alert" className="text-sm text-destructive">{rootError}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {t("cancel")}
            </Button>
            <Button type="submit" variant={destructive ? "destructive" : "default"} disabled={form.formState.isSubmitting}>
              {form.formState.isSubmitting ? t("saving") : confirmLabel ?? t("confirm")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export { StaffApiError };
