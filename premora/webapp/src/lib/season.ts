/** The winter / New Year season: dates are Tashkent wall-clock time (UTC+5, no daylight saving). */

const TASHKENT_OFFSET_MS = 5 * 60 * 60 * 1000;
const MINUTE = 60_000;

export type NewYearMoment =
  | { kind: "countdown"; days: number; hours: number; minutes: number }
  | { kind: "celebrate"; year: number };

/** Shifts an instant so that its UTC fields read as Tashkent wall-clock time. */
function tashkentClock(now: Date): Date {
  return new Date(now.getTime() + TASHKENT_OFFSET_MS);
}

/** 1 December – 14 January (the "old New Year"), so the theme switches itself on and off. */
export function isWinter(now: Date = new Date()): boolean {
  const local = tashkentClock(now);
  const month = local.getUTCMonth();
  return month === 11 || (month === 0 && local.getUTCDate() <= 14);
}

/** Time left until midnight on 1 January in Tashkent, or a greeting once it has passed. */
export function newYearMoment(now: Date = new Date()): NewYearMoment | null {
  if (!isWinter(now)) return null;
  const local = tashkentClock(now);
  if (local.getUTCMonth() === 0) return { kind: "celebrate", year: local.getUTCFullYear() };
  const midnight = Date.UTC(local.getUTCFullYear() + 1, 0, 1) - TASHKENT_OFFSET_MS;
  const left = Math.ceil((midnight - now.getTime()) / MINUTE);
  return {
    kind: "countdown",
    days: Math.floor(left / (24 * 60)),
    hours: Math.floor((left % (24 * 60)) / 60),
    minutes: left % 60,
  };
}

/** Marks <html data-season="winter"> while the season is on; call once before the first paint. */
export function applySeason(now: Date = new Date()): void {
  if (isWinter(now)) document.documentElement.dataset.season = "winter";
}

export function winterOn(): boolean {
  return document.documentElement.dataset.season === "winter";
}
