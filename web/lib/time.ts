/** All staff times are shown in Dar es Salaam time (EAT), in the active locale. */
export const TIME_ZONE = "Africa/Dar_es_Salaam";

function intlLocale(locale: string): string {
  return locale === "sw" ? "sw-TZ" : "en-GB";
}

function toDate(value: string | Date): Date {
  return value instanceof Date ? value : new Date(value);
}

export function formatDateTime(value: string | Date | null | undefined, locale = "en"): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(toDate(value));
}

export function formatDate(value: string | Date | null | undefined, locale = "en"): string {
  if (!value) return "—";
  // A bare YYYY-MM-DD is a calendar date: format it at noon EAT so it never shifts a day.
  const date =
    typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
      ? new Date(`${value}T12:00:00+03:00`)
      : toDate(value);
  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(date);
}

export function formatTime(value: string | Date | null | undefined, locale = "en"): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(intlLocale(locale), {
    timeZone: TIME_ZONE,
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(toDate(value));
}
