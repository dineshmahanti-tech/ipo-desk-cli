const MONTHS: Record<string, number> = {
  jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5,
  jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11
};

export function formatIstTimestamp(date: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  }).formatToParts(date);
  const value = (type: string) => parts.find((part) => part.type === type)?.value ?? '';
  return `${value('year')}-${value('month')}-${value('day')}T${value('hour')}:${value('minute')}:${value('second')}+05:30`;
}

export function formatIstDate(date: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: 'short',
    day: '2-digit'
  }).format(date);
}

export function parseExplicitIpoDate(raw: string | null | undefined): Date | null {
  if (!raw || /^(tbd|n\/a|pending|unknown)$/i.test(raw.trim())) return null;
  const cleaned = raw.replace(/^today,?\s*/i, '').trim();
  let year: number;
  let month: number;
  let day: number;

  const iso = cleaned.match(/^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T\s].*)?$/);
  const textual = cleaned.match(/(\d{1,2})[-\s]([A-Za-z]{3,9})[-,\s]+(\d{4})/);
  if (iso) {
    year = Number(iso[1]);
    month = Number(iso[2]) - 1;
    day = Number(iso[3]);
  } else if (textual) {
    year = Number(textual[3]);
    month = MONTHS[textual[2].slice(0, 3).toLowerCase()];
    day = Number(textual[1]);
  } else {
    return null;
  }

  const date = new Date(Date.UTC(year, month, day));
  if (
    !Number.isInteger(month) ||
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month ||
    date.getUTCDate() !== day
  ) return null;
  return date;
}
