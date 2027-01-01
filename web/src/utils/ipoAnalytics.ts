import type { DiaryEntry } from './ipoDiaryStore';
import type { IpoEntry } from '../lib/types';

export function calcOpportunityCost(
  ipoGainPct: number,
  lotCost = 15000,
  benchmarkAnnualPct = 7,
  holdingDays = 10
): { ipoRs: number; benchPct: number; benchRs: number; diffRs: number } {
  const ipoRs = Math.round((lotCost * ipoGainPct) / 100);
  const benchPct = Number(((benchmarkAnnualPct * holdingDays) / 365).toFixed(2));
  const benchRs = Math.round((lotCost * benchPct) / 100);
  return { ipoRs, benchPct, benchRs, diffRs: ipoRs - benchRs };
}

export function calcLuckStreak(
  entries: DiaryEntry[],
  avgRetailSub = 20
): { currentStreak: number; longestStreak: number; badge: string; probNote: string } {
  let cur = 0;
  let longest = 0;
  let activeCur = 0;
  for (let i = 0; i < entries.length; i++) {
    if (entries[i].status === 'Not Allotted') {
      cur += 1;
      longest = Math.max(longest, cur);
    } else {
      cur = 0;
    }
  }
  for (const e of entries) {
    if (e.status === 'Not Allotted') activeCur += 1;
    else break;
  }

  let badge = 'ASBA Regular';
  if (longest >= 8) badge = 'Certified Unlucky Legend';
  else if (entries.some((e) => ['Allotted', 'Exited', 'Holding'].includes(e.status))) {
    const allottedCount = entries.filter((e) => ['Allotted', 'Exited', 'Holding'].includes(e.status)).length;
    if (allottedCount / Math.max(1, entries.length) >= 0.4) badge = 'Lucky Charm';
  }

  const k = Math.max(1, longest || activeCur);
  const sub = Math.max(2, avgRetailSub);
  const missProbPct = Math.round(Math.pow(1 - 1 / sub, k) * 100);
  const probNote =
    k > 0
      ? `At ${sub}x retail sub, missing ${k} in a row happens ~${missProbPct}% of the time.`
      : 'Log your applications to track your allotment streak & probability.';

  return { currentStreak: activeCur, longestStreak: longest, badge, probNote };
}

export const BINGO_SQUARES = [
  '100% OFS',
  'GMP > 40% & QIB < 1x',
  'P/E > 80x',
  'Debt Repayment Only',
  'Pre-IPO Profit Spike',
  'Related-Party Loans',
  'No Anchor Buyers',
  'Tiny Float Trap',
  'Legal / Audit Flags'
];

export function autoFlagBingo(ipo: IpoEntry): boolean[] {
  const ofs = Number(ipo.ofs_pct || 0);
  const gmp = Number(ipo.gmp_pct || 0);
  const qib = Number(ipo.sub_qib || 0);
  const flagsText = (ipo.red_flags || []).join(' ').toLowerCase();
  const isTiny = Boolean(ipo.is_sme) || String(ipo.max_day1_move || '').includes('5%');

  return [
    ofs >= 95,
    gmp >= 40 && qib < 1,
    flagsText.includes('p/e') && flagsText.includes('80'),
    flagsText.includes('debt'),
    flagsText.includes('spike') || flagsText.includes('pre-ipo'),
    flagsText.includes('related'),
    flagsText.includes('anchor'),
    isTiny,
    flagsText.includes('legal') || flagsText.includes('audit')
  ];
}

const WIN_LINES = [
  [0, 1, 2], [3, 4, 5], [6, 7, 8],
  [0, 3, 6], [1, 4, 7], [2, 5, 8],
  [0, 4, 8], [2, 4, 6]
];

export function checkBingoWin(state: boolean[]): boolean {
  return WIN_LINES.some(([a, b, c]) => Boolean(state[a] && state[b] && state[c]));
}

export interface SectorTile {
  sector: string;
  count: number;
  avgGainPct: number;
  hitRatePct: number;
  items: Array<{ name: string; gainPct: number }>;
}

export function groupBySector(
  ipos: IpoEntry[],
  records: Array<{ name: string; actual: number }>
): SectorTile[] {
  const sectorMap = new Map<string, Array<{ name: string; gainPct: number }>>();
  const ipoSectorLookup = new Map<string, string>();
  for (const ipo of ipos) {
    const raw = String(ipo.sector || '').trim();
    const clean = !raw || ['mainboard', 'sme', 'general'].includes(raw.toLowerCase()) ? 'General' : raw;
    ipoSectorLookup.set(ipo.name.toLowerCase(), clean);
  }
  for (const r of records) {
    const sec = ipoSectorLookup.get(r.name.toLowerCase()) || 'Mainboard';
    const arr = sectorMap.get(sec) || [];
    arr.push({ name: r.name, gainPct: r.actual });
    sectorMap.set(sec, arr);
  }
  return Array.from(sectorMap.entries()).map(([sector, items]) => {
    const count = items.length;
    const avgGainPct = Number((items.reduce((s, x) => s + x.gainPct, 0) / Math.max(1, count)).toFixed(1));
    const hits = items.filter((x) => x.gainPct > 0).length;
    return { sector, count, avgGainPct, hitRatePct: Math.round((hits / Math.max(1, count)) * 100), items };
  });
}
