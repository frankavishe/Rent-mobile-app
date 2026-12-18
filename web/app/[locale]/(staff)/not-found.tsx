import { getTranslations } from "next-intl/server";

export default async function NotFound() {
  const t = await getTranslations("common");
  return (
    <div className="rounded-md border bg-background p-6">
      <h1 className="font-semibold">{t("notFound")}</h1>
      <p className="text-sm text-muted-foreground">{t("notFoundBody")}</p>
    </div>
  );
}
