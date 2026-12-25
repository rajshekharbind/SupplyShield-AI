/** Display formatting for dates, durations and rupee amounts. */

export const DEFAULT_LOCALE = "en-IN";
export const DEFAULT_TIME_ZONE = "Asia/Kolkata";
export const INVALID_FALLBACK = "—";

export interface DateTimeFormatConfig {
  /** IANA time zone, e.g. an org or user preference. */
  timeZone?: string;
  locale?: string;
  fallback?: string;
}

// "2026-12-22T10:18:02Z", "2026-12-22T15:48:02+05:30" or "2026-12-22 10:18:02 UTC"
const TIMESTAMP =
  /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)(?: ?(Z|UTC|[+-]\d{2}:?\d{2}))?$/;

/** Parses a timestamp. A value without a zone is read as UTC. */
function parseTimestamp(value: string): Date | null {
  const match = TIMESTAMP.exec(value.trim());
  if (!match) return null;
  const [, day, time, zone = "Z"] = match;

  // Date rolls 2026-02-30 over into March, so check the calendar day first.
  const calendarDay = new Date(`${day}T00:00:00Z`);
  if (Number.isNaN(calendarDay.getTime()) || !calendarDay.toISOString().startsWith(day)) {
    return null;
  }

  const offset = zone === "Z" || zone === "UTC" ? "Z" : zone.replace(/^([+-]\d{2}):?(\d{2})$/, "$1:$2");
  const date = new Date(`${day}T${time}${offset}`);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** Formats a timestamp for display, in IST unless another zone is given. */
export function formatDateTimeIST(
  value: string | Date | null | undefined,
  { timeZone = DEFAULT_TIME_ZONE, locale = DEFAULT_LOCALE, fallback = INVALID_FALLBACK }: DateTimeFormatConfig = {},
): string {
  const date = typeof value === "string" ? parseTimestamp(value) : value;
  if (!date || Number.isNaN(date.getTime())) return fallback;

  const options: Intl.DateTimeFormatOptions = {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h12",
    timeZoneName: "short",
  };
  try {
    return new Intl.DateTimeFormat(locale, { ...options, timeZone }).format(date);
  } catch {
    // Unknown zone or malformed locale: use the defaults instead of crashing the page.
    return new Intl.DateTimeFormat(DEFAULT_LOCALE, { ...options, timeZone: DEFAULT_TIME_ZONE }).format(date);
  }
}

/** Formats a signed offset from now: 145 -> "in 2h 25m", -5 -> "5m ago". */
export function formatRelativeMinutes(minutes: number | null | undefined): string {
  if (minutes == null || !Number.isFinite(minutes)) return INVALID_FALLBACK;
  const total = Math.round(Math.abs(minutes));
  if (total === 0) return "now";

  const hours = Math.floor(total / 60);
  const rest = total % 60;
  const span = [hours ? `${hours}h` : "", rest ? `${rest}m` : ""].filter(Boolean).join(" ");
  return minutes > 0 ? `in ${span}` : `${span} ago`;
}

/** Formats rupees with Indian digit grouping: 125000 -> "₹1,25,000". */
export function formatInr(amount: number | null | undefined, fractionDigits?: number): string {
  if (amount == null || !Number.isFinite(amount)) return INVALID_FALLBACK;
  return new Intl.NumberFormat(DEFAULT_LOCALE, {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: fractionDigits ?? 0,
    maximumFractionDigits: fractionDigits ?? 2,
  }).format(amount);
}
