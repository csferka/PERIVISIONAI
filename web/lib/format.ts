const MONTHS = [
  "yanvar", "fevral", "mart", "aprel", "may", "iyun",
  "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
];

const TZ = "Asia/Tashkent";

function parts(iso: string) {
  const d = new Date(iso);
  const get = (opts: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-GB", { timeZone: TZ, ...opts }).format(d);
  return {
    day: Number(get({ day: "numeric" })),
    month: Number(get({ month: "numeric" })) - 1,
    year: Number(get({ year: "numeric" })),
    time: get({ hour: "2-digit", minute: "2-digit", hour12: false }),
  };
}

/** "19-sentabr" (and the year when it is not the current one). */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const p = parts(iso);
  const thisYear = parts(new Date().toISOString()).year;
  return `${p.day}-${MONTHS[p.month]}${p.year !== thisYear ? ` ${p.year}` : ""}`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return `${formatDate(iso)}, ${parts(iso).time}`;
}

/** "3 daqiqa oldin" / "2 soat oldin" / date. */
export function timeAgo(iso: string, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (seconds < 60) return "hozirgina";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} daqiqa oldin`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} soat oldin`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days} kun oldin`;
  return formatDate(iso);
}

export function formatWeek(week: number | null, day?: number | null): string {
  if (week === null) return "—";
  return day ? `${week}-hafta, ${day}-kun` : `${week}-hafta`;
}
