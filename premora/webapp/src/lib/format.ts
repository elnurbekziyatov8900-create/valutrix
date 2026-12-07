/** Number, money and date formatting. Money is whole so'm, grouped with a narrow no-break space. */

const NNBSP = " ";

export function groupDigits(n: number): string {
  const sign = n < 0 ? "−" : "";
  const digits = Math.abs(Math.trunc(n)).toString();
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, NNBSP);
}

export function formatMoney(n: number): string {
  return `${groupDigits(n)} so'm`;
}

/** Parses user input like "50 000" or "50,000" into an integer (NaN when empty). */
export function parseAmount(input: string): number {
  const digits = input.replace(/[^\d]/g, "");
  return digits ? Number.parseInt(digits, 10) : Number.NaN;
}

const LOCALES: Record<string, string> = { uz: "uz-UZ", ru: "ru-RU", en: "en-GB" };

/** Browsers' uz-UZ data is patchy ("M12"), so Uzbek dates are built by hand. */
const UZ_MONTHS = ["yan", "fev", "mar", "apr", "may", "iyn", "iyl", "avg", "sen", "okt", "noy", "dek"];

export function formatDate(iso: string | null | undefined, lang: string, withTime = true): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  if (lang === "uz") {
    const pad = (n: number) => String(n).padStart(2, "0");
    const day = `${date.getDate()}-${UZ_MONTHS[date.getMonth()]}`;
    return withTime ? `${day}, ${pad(date.getHours())}:${pad(date.getMinutes())}` : `${day} ${date.getFullYear()}`;
  }
  const options: Intl.DateTimeFormatOptions = withTime
    ? { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }
    : { day: "numeric", month: "short", year: "numeric" };
  try {
    return new Intl.DateTimeFormat(LOCALES[lang] ?? "en-GB", options).format(date);
  } catch {
    return date.toISOString().slice(0, 16).replace("T", " ");
  }
}

/** "@ali" from "ali", "@ali" or "https://t.me/ali". */
export function normalizeUsername(raw: string): string {
  const cleaned = raw.trim().replace(/^https?:\/\/t\.me\//i, "").replace(/^@+/, "");
  return cleaned ? `@${cleaned}` : "";
}
