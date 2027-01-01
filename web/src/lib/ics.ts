/** RFC-5545 dynamic .ics calendar event generator for WeLoveIPO (zero hardcoding). */
import type { IpoEntry } from './types';

function parseIstDateStr(raw: string | undefined): Date | null {
  if (!raw || /^(tbd|n\/a|pending|unknown)$/i.test(raw.trim())) return null;
  const cleaned = raw.replace(/^today,?\s*/i, '').trim();
  const parsed = Date.parse(cleaned.includes('202') ? cleaned : `${cleaned} ${new Date().getFullYear()}`);
  return Number.isFinite(parsed) ? new Date(parsed) : null;
}

function toIcsUtc(dt: Date): string {
  return dt.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
}

function escapeIcs(text: string): string {
  return String(text || '').replace(/([,;\\])/g, '\\$1').replace(/\n/g, '\\n');
}

export function buildIpoCalendarIcs(ipo: IpoEntry): string {
  const events: string[] = [];
  const nowStamp = toIcsUtc(new Date());
  const slug = ipo.name.toLowerCase().replace(/[^a-z0-9]+/g, '-');

  const addEvt = (uid: string, start: Date, durationMin: number, summary: string, desc: string) => {
    const end = new Date(start.getTime() + durationMin * 60000);
    events.push(
      [
        'BEGIN:VEVENT',
        `UID:${uid}@weloveipo.pages.dev`,
        `DTSTAMP:${nowStamp}`,
        `DTSTART:${toIcsUtc(start)}`,
        `DTEND:${toIcsUtc(end)}`,
        `SUMMARY:${escapeIcs(summary)}`,
        `DESCRIPTION:${escapeIcs(desc)}`,
        'END:VEVENT'
      ].join('\r\n')
    );
  };

  // Day-3 cutoff reminder (3:15 PM IST = 09:45 UTC)
  if (ipo.countdown_target) {
    const cd = new Date(ipo.countdown_target);
    if (Number.isFinite(cd.getTime())) {
      const remind = new Date(cd.getTime() - 105 * 60000); // 1h45m before 5 PM close
      addEvt(
        `${slug}-cutoff`,
        remind,
        30,
        `${ipo.name} — IPO Closing Cutoff`,
        `Verdict: ${ipo.verdict} | Sub: ${ipo.sub_total || '0x'} | GMP: ${ipo.gmp_text || 'N/A'} | Lot: ${ipo.lot_cost || 'N/A'}. Approve UPI mandate before 5:00 PM IST.`
      );
    }
  }

  // Allotment evening check (7:00 PM IST = 13:30 UTC)
  const allotDt = parseIstDateStr(ipo.allotment_date);
  if (allotDt) {
    const start = new Date(Date.UTC(allotDt.getUTCFullYear(), allotDt.getUTCMonth(), allotDt.getUTCDate(), 13, 30, 0));
    addEvt(
      `${slug}-allot`,
      start,
      30,
      `${ipo.name} — Allotment Check`,
      `Registrar: ${ipo.registrar || 'See AllotHub'}. Check status at https://weloveipo.pages.dev`
    );
  }

  // Listing morning check (9:45 AM IST = 04:15 UTC)
  const listDt = parseIstDateStr(ipo.listing_date);
  if (listDt) {
    const start = new Date(Date.UTC(listDt.getUTCFullYear(), listDt.getUTCMonth(), listDt.getUTCDate(), 4, 15, 0));
    addEvt(
      `${slug}-list`,
      start,
      30,
      `${ipo.name} — Listing Day Pre-Open (CDSL TPIN)`,
      `Authorize CDSL TPIN before 9:00 AM IST. Watch 9:45 AM pre-open & 10:00 AM exit. Circuit: ${ipo.max_day1_move || 'TBD'}.`
    );
  }

  return [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//WeLoveIPO//Calendar//EN',
    'CALSCALE:GREGORIAN',
    ...events,
    'END:VCALENDAR'
  ].join('\r\n');
}

export function downloadIpoIcs(ipo: IpoEntry): void {
  const ics = buildIpoCalendarIcs(ipo);
  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `weloveipo-${ipo.name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.ics`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
