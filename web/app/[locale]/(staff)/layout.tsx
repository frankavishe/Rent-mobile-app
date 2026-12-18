import { AppShell } from "@/components/app-shell";
import { getOne } from "@/lib/api.server";
import { StaffProvider } from "@/lib/meta-context";
import type { Meta, StaffUser } from "@/lib/types";

export default async function StaffLayout({ children }: LayoutProps<"/[locale]">) {
  const [user, meta] = await Promise.all([getOne<StaffUser>("me/"), getOne<Meta>("meta/")]);
  return (
    <StaffProvider user={user} meta={meta}>
      <AppShell>{children}</AppShell>
    </StaffProvider>
  );
}
