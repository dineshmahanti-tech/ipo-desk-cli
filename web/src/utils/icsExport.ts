import type { IpoEntry } from '../lib/types';

function toIcsUtc(dateStr: string | null | undefined, hourIst: number, minIst: number): string | null {
  if (!dateStr || /tbd|n\/a/i.test(dateStr)) return null;
  const parsed = Date.parse(`${dateStr} ${new Date().getFullYear()}`);
  const ts = Number.isFinite(parsed) ? parsed : Date.parse(dateStr);
  if (!Number.isFinite(ts)) return null;
  const d = new Date(ts);
  // Convert IST (UTC+05:30) wall time into UTC timestamp for RFC-5545 DTSTART/DTEND
  const utc = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), hourIst - 5, minIst - 30, 0);
  const pad = (n: number) => String(n).padStart(2, '0');
  const u = new Date(utc);
  return `${u.getUTCFullYear()}${pad(u.getUTCMonth() + 1)}${pad(u.getUTCDate())}T${pad(u.getUTCHours())}${pad(u.getUTCMinutes())}00Z`;
}

export function downloadSmartIcs(ipo: IpoEntry): void {
  const events: string[] = [];
  const pushEvent = (uidSuffix: string, start: string | null, summary: string, desc: string) => {
    if (!start) return;
    events.push(
      'BEGIN:VEVENT',
      `UID:${String(ipo.name).replace(/\W+/g, '').toLowerCase()}-${uidSuffix}@weloveipo.pages.dev`,
      `DTSTAMP:${start}`,
      `DTSTART:${start}`,
      `DTEND:${start}`,
      `SUMMARY:${summary}`,
      `DESCRIPTION:${desc} — https://weloveipo.pages.dev`,
      'END:VEVENT'
    );
  };

  pushEvent(
    'day3',
    toIcsUtc(ipo.close_date, 14, 0),
    `${ipo.name} — Day-3 QIB Check (2:00 PM IST)`,
    'Check final QIB demand and GMP stability before broker cutoff'
  );
  pushEvent(
    'allot',
    toIcsUtc(ipo.allotment_date, 18, 0),
    `${ipo.name} — Allotment Check`,
    'Check official registrar allotment status'
  );
  pushEvent(
    'listing',
    toIcsUtc(ipo.listing_date, 9, 45),
    `${ipo.name} — Pre-Open Discovery (9:45 AM IST)`,
    'Watch equilibrium opening price discovery before 10:00 AM IST'
  );

  if (events.length === 0) return;

  const ics = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//WeLoveIPO//SmartReminder//EN',
    ...events,
    'END:VCALENDAR'
  ].join('\r\n');

  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `weloveipo-${String(ipo.name).toLowerCase().replace(/[^a-z0-9]+/g, '-')}.ics`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
