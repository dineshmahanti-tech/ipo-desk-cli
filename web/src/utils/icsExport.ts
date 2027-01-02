/** Generate user-triggered calendar reminders from explicit IPO lifecycle dates. */
import type { IpoEntry } from '../lib/types';
import { APP_ORIGIN } from '../lib/config';
import { parseExplicitIpoDate } from '../lib/ipoDates';
import { debugLog } from './debugLog';

function toIcsUtc(dateStr: string | null | undefined, hourIst: number, minIst: number): string | null {
  const d = parseExplicitIpoDate(dateStr);
  if (!d) return null;
  // Why: RFC-5545 UTC values must preserve the intended IST wall-clock reminder time.
  const utc = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), hourIst - 5, minIst - 30, 0);
  const pad = (n: number) => String(n).padStart(2, '0');
  const u = new Date(utc);
  return `${u.getUTCFullYear()}${pad(u.getUTCMonth() + 1)}${pad(u.getUTCDate())}T${pad(u.getUTCHours())}${pad(u.getUTCMinutes())}00Z`;
}

/** Generate an iCalendar file in UTC from the supplied dates expressed as IST wall times. */
export function downloadSmartIcs(ipo: IpoEntry): void {
  const traceId = debugLog.time('export.ics');
  const events: string[] = [];
  const pushEvent = (uidSuffix: string, start: string | null, summary: string, desc: string) => {
    if (!start) return;
    events.push(
      'BEGIN:VEVENT',
      `UID:${String(ipo.name).replace(/\W+/g, '').toLowerCase()}-${uidSuffix}@${new URL(APP_ORIGIN).host}`,
      `DTSTAMP:${start}`,
      `DTSTART:${start}`,
      `DTEND:${start}`,
      `SUMMARY:${summary}`,
      `DESCRIPTION:${desc} — ${APP_ORIGIN}`,
      'END:VEVENT'
    );
  };

  pushEvent(
    'day3',
    toIcsUtc(ipo.countdown_target || ipo.close_date, 14, 0),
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

  if (events.length === 0) {
    debugLog.timeEnd('export.ics', { eventCount: 0 }, { traceId });
    debugLog.debug('export.ics_skipped', { reason: 'no_valid_dates' }, { traceId });
    return;
  }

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
  debugLog.timeEnd('export.ics', { eventCount: events.length }, { traceId });
  debugLog.info('export.ics_created', { eventCount: events.length }, { traceId });
}
