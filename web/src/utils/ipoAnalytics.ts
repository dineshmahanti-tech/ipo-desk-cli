/** Pure calculations for diary analytics and live-feed sector summaries. */
import type { DiaryEntry } from './ipoDiaryStore';
import type { IpoEntry, TrackRecordEntry } from '../lib/types';
import { finiteMetric } from '../lib/ipoMetrics';
import { debugLog } from './debugLog';

/** Compare a supplied IPO return with a simple annualized benchmark estimate. */
export function calcOpportunityCost(
  ipoGainPct: number,
  lotCost: number,
  benchmarkAnnualPct: number,
  holdingDays: number
): { ipoRs: number | null; benchPct: number | null; benchRs: number | null; diffRs: number | null } {
  if (![ipoGainPct, lotCost, benchmarkAnnualPct, holdingDays].every(Number.isFinite) || lotCost <= 0 || holdingDays < 0) {
    // Why: Invalid numeric inputs must remain unavailable rather than turn into plausible zero-return analytics.
    debugLog.debug('analytics.invalid_opportunity_cost_input');
    return { ipoRs: null, benchPct: null, benchRs: null, diffRs: null };
  }
  const ipoRs = Math.round((lotCost * ipoGainPct) / 100);
  // Why: Use elapsed holding days to express the annual benchmark on the same simple-return basis.
  const benchPct = Number(((benchmarkAnnualPct * holdingDays) / 365).toFixed(2));
  const benchRs = Math.round((lotCost * benchPct) / 100);
  if (![ipoRs, benchPct, benchRs].every(Number.isFinite)) {
    debugLog.debug('analytics.non_finite_opportunity_cost');
    return { ipoRs: null, benchPct: null, benchRs: null, diffRs: null };
  }
  const diffRs = ipoRs - benchRs;
  if (!Number.isFinite(diffRs)) {
    debugLog.debug('analytics.non_finite_opportunity_difference');
    return { ipoRs: null, benchPct: null, benchRs: null, diffRs: null };
  }
  return { ipoRs, benchPct, benchRs, diffRs };
}

/** Calculate current and longest consecutive non-allotment runs and their estimated likelihood. */
export function calcLuckStreak(
  entries: DiaryEntry[],
  avgRetailSub: number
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
  const sub = Number.isFinite(avgRetailSub) && avgRetailSub > 0 ? Math.max(2, avgRetailSub) : null;
  const missProbPct = sub === null ? null : Math.round(Math.pow(1 - 1 / sub, k) * 100);
  const probNote =
    k > 0 && sub !== null && missProbPct !== null
      ? `At ${sub}x retail sub, missing ${k} in a row happens ~${missProbPct}% of the time.`
      : sub === null
        ? 'Retail subscription input unavailable; enter a valid value to estimate streak odds.'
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

/** Mark configured risk patterns in the supplied IPO's current metrics and flags. */
export function autoFlagBingo(ipo: IpoEntry): boolean[] {
  const ofs = finiteMetric(ipo.ofs_pct);
  const gmp = finiteMetric(ipo.gmp_pct);
  const qib = finiteMetric(ipo.sub_qib);
  const flagsText = (ipo.red_flags || []).join(' ').toLowerCase();
  const isTiny = Boolean(ipo.is_sme) || String(ipo.max_day1_move || '').includes('5%');

  return [
    ofs !== null && ofs >= 95,
    gmp !== null && qib !== null && gmp >= 40 && qib < 1,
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

/** Return whether the supplied 3×3 bingo state contains any winning line. */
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

/** Group listing outcomes by their matching IPO sector and compute average gain and hit rate. */
export function groupBySector(
  ipos: IpoEntry[],
  records: Array<{ name: string; actual: number }>
): SectorTile[] {
  const sectorMap = new Map<string, Array<{ name: string; gainPct: number }>>();
  const ipoSectorLookup = new Map<string, string>();
  for (const ipo of ipos) {
    const raw = String(ipo.sector || '').trim();
    const clean = !raw || ['mainboard', 'sme', 'general'].includes(raw.toLowerCase()) ? 'Sector unavailable' : raw;
    ipoSectorLookup.set(ipo.name.toLowerCase(), clean);
  }
  for (const r of records) {
    const sec = ipoSectorLookup.get(r.name.toLowerCase()) || 'Sector unavailable';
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

export interface DiaryBehaviorPatterns {
  enoughData: boolean;
  highGmpApplicationPct: number | null;
  highQibApplicationPct: number | null;
  mainboardPct: number | null;
  smePct: number | null;
  allotmentHitRatePct: number | null;
  averageAppliedListingReturn: number | null;
  averageSkippedListingReturn: number | null;
  summary: string;
}

export function summarizeDiaryBehaviorPatterns(
  entries: DiaryEntry[],
  ipos: IpoEntry[],
  trackRecord: TrackRecordEntry[]
): DiaryBehaviorPatterns {
  if (entries.length < 5) {
    return {
      enoughData: false,
      highGmpApplicationPct: null,
      highQibApplicationPct: null,
      mainboardPct: null,
      smePct: null,
      allotmentHitRatePct: null,
      averageAppliedListingReturn: null,
      averageSkippedListingReturn: null,
      summary: 'Needs at least 5 diary entries for factual personal patterns.'
    };
  }
  const lookup = new Map(ipos.map((ipo) => [ipo.name.toLowerCase(), ipo]));
  const matched = entries.map((entry) => ({ entry, ipo: lookup.get(entry.name.toLowerCase()) })).filter((row) => row.ipo);
  const highGmp = matched.filter(({ ipo }) => finiteMetric(ipo?.gmp_pct) !== null && (finiteMetric(ipo?.gmp_pct) ?? 0) >= 10);
  const highQib = matched.filter(({ ipo }) => finiteMetric(ipo?.sub_qib) !== null && (finiteMetric(ipo?.sub_qib) ?? 0) >= 5);
  const mainboard = matched.filter(({ ipo }) => ipo && !ipo.is_sme);
  const sme = matched.filter(({ ipo }) => ipo && ipo.is_sme);
  const allotted = entries.filter((entry) => ['Allotted', 'Exited', 'Holding'].includes(entry.status)).length;

  const appliedNames = new Set(entries.map((entry) => entry.name.toLowerCase()));
  const appliedReturns = trackRecord
    .filter((record) => appliedNames.has(record.name.toLowerCase()))
    .map((record) => finiteMetric(record.actual_listing_pct ?? record.actual_gain_pct))
    .filter((value): value is number => value !== null);
  const skippedReturns = trackRecord
    .filter((record) => !appliedNames.has(record.name.toLowerCase()))
    .map((record) => finiteMetric(record.actual_listing_pct ?? record.actual_gain_pct))
    .filter((value): value is number => value !== null);
  const average = (values: number[]) => values.length ? Number((values.reduce((sum, value) => sum + value, 0) / values.length).toFixed(1)) : null;

  const highGmpApplicationPct = matched.length ? Math.round(highGmp.length / matched.length * 100) : null;
  const highQibApplicationPct = matched.length ? Math.round(highQib.length / matched.length * 100) : null;
  const mainboardPct = matched.length ? Math.round(mainboard.length / matched.length * 100) : null;
  const smePct = matched.length ? Math.round(sme.length / matched.length * 100) : null;
  const allotmentHitRatePct = Math.round(allotted / entries.length * 100);

  return {
    enoughData: true,
    highGmpApplicationPct,
    highQibApplicationPct,
    mainboardPct,
    smePct,
    allotmentHitRatePct,
    averageAppliedListingReturn: average(appliedReturns),
    averageSkippedListingReturn: average(skippedReturns),
    summary: `Across ${entries.length} logged entries: ${allotmentHitRatePct}% marked allotted/holding/exited.`
  };
}
