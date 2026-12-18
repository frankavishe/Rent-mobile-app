import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";

import en from "@/messages/en.json";
import sw from "@/messages/sw.json";
import { StaffProvider } from "@/lib/meta-context";
import type { Meta, StaffUser } from "@/lib/types";

export const testUser: StaffUser = { id: 1, phone: "+255711000001", full_name: "Demo Staff", role: "staff", is_superuser: false };
export const testMeta: Meta = {
  console: { mobile_money: true, bank: true, payouts: true, lender: true, bill_pay: true },
  languages: ["en", "sw"],
  public_base_url: "http://localhost:8000",
};

export function renderStaff(ui: React.ReactElement, { locale = "en", meta = testMeta }: { locale?: "en" | "sw"; meta?: Meta } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : sw} timeZone="Africa/Dar_es_Salaam">
      <QueryClientProvider client={client}>
        <StaffProvider meta={meta} user={testUser}>{ui}</StaffProvider>
      </QueryClientProvider>
    </NextIntlClientProvider>,
  );
}
