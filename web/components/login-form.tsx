"use client";

import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { safeNext } from "@/lib/safe-next";

export const RESEND_SECONDS = 60;

type Step = "phone" | "code";

const CODE_ERRORS: Record<string, string> = {
  invalid_code: "wrongCode",
  code_expired: "expired",
  too_many_attempts: "tooManyAttempts",
  otp_rate_limited: "rateLimited",
  invalid_phone: "invalidPhone",
};

async function post(path: string, body: unknown) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

export function LoginForm() {
  const t = useTranslations("login");
  const tc = useTranslations("common");
  const locale = useLocale();
  const params = useSearchParams();
  const [step, setStep] = useState<Step>("phone");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(0);

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  function errorFor(codeName: string | undefined) {
    return t(CODE_ERRORS[codeName ?? ""] ?? "genericError");
  }

  async function requestCode() {
    setBusy(true);
    setError(null);
    try {
      const res = await post("/api/auth/request", { phone });
      if (!res.ok) {
        setError(errorFor(res.data.code));
        return;
      }
      setStep("code");
      setCode("");
      setWait(RESEND_SECONDS);
    } catch {
      setError(t("genericError"));
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    if (!/^\d{6}$/.test(code)) {
      setError(t("codeFormat"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await post("/api/auth/verify", { phone, code });
      if (!res.ok) {
        // Wrong code and "not staff" look the same (research R3).
        setError(res.data.code === "code_expired" || res.data.code === "too_many_attempts" ? errorFor(res.data.code) : t("wrongCode"));
        return;
      }
      window.location.assign(safeNext(params.get("next"), `/${locale}/dashboard`));
    } catch {
      setError(t("genericError"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="w-full max-w-sm">
      <CardHeader>
        <CardTitle>{t("title")}</CardTitle>
        <CardDescription>{t("subtitle")}</CardDescription>
      </CardHeader>
      <CardContent>
        {step === "phone" ? (
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void requestCode();
            }}
          >
            <Label htmlFor="phone">{t("phoneLabel")}</Label>
            <Input
              id="phone"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder={t("phoneHint")}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={busy || !phone.trim()}>
              {busy ? t("sending") : t("sendCode")}
            </Button>
          </form>
        ) : (
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void verify();
            }}
          >
            <p className="text-sm text-muted-foreground">{t("codeSent", { phone })}</p>
            <Label htmlFor="code">{t("codeLabel")}</Label>
            <Input
              id="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              required
            />
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={busy}>
              {busy ? t("verifying") : t("verify")}
            </Button>
            <div className="flex items-center justify-between gap-2 text-sm">
              {wait > 0 ? (
                <span className="text-muted-foreground" data-testid="resend-timer">
                  {t("resendIn", { seconds: wait })}
                </span>
              ) : (
                <Button type="button" variant="link" className="px-0" onClick={() => void requestCode()} disabled={busy}>
                  {t("resend")}
                </Button>
              )}
              <Button
                type="button"
                variant="link"
                className="px-0"
                onClick={() => {
                  setStep("phone");
                  setError(null);
                }}
              >
                {t("changePhone")}
              </Button>
            </div>
          </form>
        )}
        <p className="sr-only">{tc("appName")}</p>
      </CardContent>
    </Card>
  );
}
