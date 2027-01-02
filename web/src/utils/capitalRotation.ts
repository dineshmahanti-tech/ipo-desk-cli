import type { IpoEntry } from '../lib/types';
import { parseExplicitIpoDate } from '../lib/ipoDates';
import { debugLog } from './debugLog';

export type IpoCategory = 'Retail' | 'sNII' | 'bNII';

export interface MandateTimeline {
  close: string;
  allotment: string;
  refund: string;
  listing: string;
}

export interface CapitalAllocation {
  name: string;
  category: IpoCategory;
  lotCost: number | null;
  lots: number;
  blocked: number;
  closeDate: string;
  allotmentDate: string;
  refundDate: string;
  listingDate: string;
  timeline: MandateTimeline;
}

export function formatIstCalendarDate(date: Date | null): string {
  if (!date) return 'Unavailable';
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: 'short',
    day: '2-digit'
  }).format(date);
}

export function nextTradingCalendarDay(date: Date | null, offset: number): Date | null {
  if (!date || !Number.isFinite(offset) || offset < 0) return null;
  const result = new Date(date);
  let remaining = offset;
  while (remaining > 0) {
    result.setUTCDate(result.getUTCDate() + 1);
    const day = result.getUTCDay();
    if (day !== 0 && day !== 6) remaining -= 1;
  }
  return result;
}

export function buildMandateTimeline(ipo: IpoEntry): MandateTimeline {
  const close = parseExplicitIpoDate(ipo.close_date);
  const allotment = parseExplicitIpoDate(ipo.allotment_date);
  const refund = parseExplicitIpoDate(ipo.refund_date);
  const listing = parseExplicitIpoDate(ipo.listing_date);

  // Why: T+ labels must never invent a missing official date, especially when refunds/listings are TBA.
  return {
    close: formatIstCalendarDate(close),
    allotment: formatIstCalendarDate(allotment),
    refund: formatIstCalendarDate(refund),
    listing: formatIstCalendarDate(listing)
  };
}

export function findRegistrarUrl(label: string | null | undefined, registrars: Array<{ label: string; url: string }>) {
  const clean = String(label || '').toLowerCase();
  if (!clean) return null;
  return registrars.find((registrar) => clean.includes(registrar.label.toLowerCase().split(' ')[0]) ||
    registrar.label.toLowerCase().includes(clean)) ?? null;
}

export function computeCapitalAllocations(
  ipos: IpoEntry[],
  liquidCapital: number,
  panCount: number,
  category: IpoCategory
): CapitalAllocation[] {
  if (!Number.isFinite(liquidCapital) || liquidCapital <= 0 || !Number.isFinite(panCount) || panCount < 1) {
    debugLog.debug('capital_rotation.invalid_input', { liquidCapital, panCount });
    return [];
  }

  const candidates = ipos
    .filter((ipo) => ['open', 'closing_today', 'upcoming'].includes(String(ipo.lifecycle_stage || '')))
    .map((ipo) => {
      const categoryCost =
        category === 'Retail'
          ? ipo.category_strategy?.retail_capital
          : category === 'sNII'
            ? ipo.category_strategy?.snii_capital
            : ipo.category_strategy?.bnii_capital;
      const lotCost = Number.isFinite(Number(categoryCost)) && Number(categoryCost) > 0
        ? Number(categoryCost)
        : Number.isFinite(Number(ipo.lot_cost_num)) && Number(ipo.lot_cost_num) > 0
          ? Number(ipo.lot_cost_num)
          : null;
      const close = parseExplicitIpoDate(ipo.close_date);
      return { ipo, lotCost, close };
    })
    .filter((row) => row.lotCost !== null)
    .sort((a, b) => (a.close?.getTime() ?? Number.MAX_SAFE_INTEGER) - (b.close?.getTime() ?? Number.MAX_SAFE_INTEGER));

  if (!candidates.length) return [];

  // Why: Every PAN may take one category application; distribute the remaining lot budget across overlapping closes.
  let remaining = liquidCapital;
  return candidates.map(({ ipo, lotCost, close }) => {
    const affordable = lotCost ? Math.floor(remaining / lotCost) : 0;
    const lots = Math.min(panCount, Math.max(0, affordable));
    const blocked = (lotCost || 0) * lots;
    remaining = Math.max(0, remaining - blocked);
    const timeline = buildMandateTimeline(ipo);
    return {
      name: ipo.name,
      category,
      lotCost,
      lots,
      blocked,
      closeDate: timeline.close,
      allotmentDate: timeline.allotment,
      refundDate: timeline.refund,
      listingDate: timeline.listing,
      timeline
    };
  });
}
