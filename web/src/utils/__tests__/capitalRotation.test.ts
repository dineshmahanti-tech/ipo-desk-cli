import { describe, expect, it } from 'vitest';
import type { IpoEntry } from '../../lib/types';
import {
  buildMandateTimeline,
  computeCapitalAllocations,
  findRegistrarUrl,
  formatIstCalendarDate,
  nextTradingCalendarDay
} from '../capitalRotation';

const ipo = (overrides: Record<string, unknown>): IpoEntry => ({ name: 'Test IPO', ...overrides }) as unknown as IpoEntry;

describe('computeCapitalAllocations', () => {
  it('returns an empty list for invalid capital or PAN inputs', () => {
    const base = ipo({ lifecycle_stage: 'open', lot_cost_num: 100000 });
    expect(computeCapitalAllocations([base], Number.NaN, 1, 'Retail')).toEqual([]);
    expect(computeCapitalAllocations([base], Number.POSITIVE_INFINITY, 1, 'Retail')).toEqual([]);
    expect(computeCapitalAllocations([base], 0, 1, 'Retail')).toEqual([]);
    expect(computeCapitalAllocations([base], -500, 1, 'Retail')).toEqual([]);
    expect(computeCapitalAllocations([base], 500000, Number.NaN, 'Retail')).toEqual([]);
    expect(computeCapitalAllocations([base], 500000, 0, 'Retail')).toEqual([]);
  });

  it('prefers category-specific lot cost and falls back to lot_cost_num', () => {
    const withStrategy = ipo({
      name: 'Strategy IPO',
      lifecycle_stage: 'open',
      category_strategy: { retail_capital: 150000, snii_capital: 300000, bnii_capital: 600000 },
      lot_cost_num: 100000
    });
    const fallback = ipo({ name: 'Fallback IPO', lifecycle_stage: 'open', lot_cost_num: 120000 });

    const retail = computeCapitalAllocations([withStrategy, fallback], 1000000, 1, 'Retail');
    expect(retail.find((row) => row.name === 'Strategy IPO')?.lotCost).toBe(150000);
    expect(retail.find((row) => row.name === 'Fallback IPO')?.lotCost).toBe(120000);

    const snii = computeCapitalAllocations([withStrategy], 1000000, 1, 'sNII');
    expect(snii[0].lotCost).toBe(300000);
    const bnii = computeCapitalAllocations([withStrategy], 1000000, 1, 'bNII');
    expect(bnii[0].lotCost).toBe(600000);
  });

  it('drops entries with invalid or missing lot costs', () => {
    const missing = ipo({ name: 'Missing Lot', lifecycle_stage: 'open' });
    const nonNumeric = ipo({ name: 'Bad Lot', lifecycle_stage: 'open', lot_cost_num: Number.NaN });
    expect(computeCapitalAllocations([missing, nonNumeric], 500000, 2, 'Retail')).toEqual([]);
  });

  it('allocates lots across overlapping closes, capped by PAN count and budget', () => {
    const rows = computeCapitalAllocations(
      [
        ipo({ name: 'Later', lifecycle_stage: 'open', lot_cost_num: 100000, close_date: '2027-01-10' }),
        ipo({ name: 'Earlier', lifecycle_stage: 'closing_today', lot_cost_num: 100000, close_date: '2027-01-05' }),
        ipo({ name: 'Broken Date', lifecycle_stage: 'upcoming', lot_cost_num: 100000, close_date: 'TBA' }),
        ipo({ name: 'Closed', lifecycle_stage: 'closed', lot_cost_num: 100000, close_date: '2027-01-01' })
      ],
      250000,
      1,
      'Retail'
    );

    expect(rows.map((row) => row.name)).toEqual(['Earlier', 'Later', 'Broken Date']);
    expect(rows[0]).toMatchObject({ lots: 1, blocked: 100000 });
    expect(rows[1]).toMatchObject({ lots: 1, blocked: 100000 });
    expect(rows[2]).toMatchObject({ lots: 0, blocked: 0 });
  });

  it('handles empty input', () => {
    expect(computeCapitalAllocations([], 500000, 1, 'Retail')).toEqual([]);
  });
});

describe('nextTradingCalendarDay', () => {
  const utc = (iso: string) => new Date(`${iso}T00:00:00Z`);

  it('keeps the same date for offset 0', () => {
    const start = utc('2027-01-05');
    expect(nextTradingCalendarDay(start, 0)?.toISOString().slice(0, 10)).toBe('2027-01-05');
  });

  it('skips weekends when shifting forward', () => {
    const friday = utc('2027-01-01');
    expect(nextTradingCalendarDay(friday, 1)?.toISOString().slice(0, 10)).toBe('2027-01-04');
    expect(nextTradingCalendarDay(friday, 2)?.toISOString().slice(0, 10)).toBe('2027-01-05');
    const saturday = utc('2027-01-02');
    expect(nextTradingCalendarDay(saturday, 1)?.toISOString().slice(0, 10)).toBe('2027-01-04');
  });

  it('returns null for invalid dates or offsets', () => {
    expect(nextTradingCalendarDay(null, 1)).toBeNull();
    const start = utc('2027-01-05');
    expect(nextTradingCalendarDay(start, Number.NaN)).toBeNull();
    expect(nextTradingCalendarDay(start, Number.POSITIVE_INFINITY)).toBeNull();
    expect(nextTradingCalendarDay(start, -1)).toBeNull();
  });
});

describe('formatIstCalendarDate', () => {
  it('returns Unavailable for null', () => {
    expect(formatIstCalendarDate(null)).toBe('Unavailable');
  });

  it('formats UTC evening as the next IST calendar day', () => {
    const formatted = formatIstCalendarDate(new Date('2027-01-02T20:00:00Z'));
    expect(formatted).toContain('2027');
    expect(formatted).toContain('03');
    expect(formatted).toContain('Jan');
  });
});

describe('buildMandateTimeline', () => {
  it('keeps TBA or invalid dates as Unavailable', () => {
    const timeline = buildMandateTimeline(
      ipo({
        close_date: '2027-01-05',
        allotment_date: 'TBA',
        refund_date: '',
        listing_date: 'pending'
      })
    );
    expect(timeline.close).toContain('2027');
    expect(timeline.allotment).toBe('Unavailable');
    expect(timeline.refund).toBe('Unavailable');
    expect(timeline.listing).toBe('Unavailable');
  });

  it('returns all Unavailable when every date is missing', () => {
    expect(buildMandateTimeline(ipo({}))).toEqual({
      close: 'Unavailable',
      allotment: 'Unavailable',
      refund: 'Unavailable',
      listing: 'Unavailable'
    });
  });
});

describe('findRegistrarUrl', () => {
  const registrars = [
    { label: 'Link Intime India', url: 'https://linkintime.example' },
    { label: 'KFin Technologies', url: 'https://kfin.example' }
  ];

  it('returns null for missing or unmatched input', () => {
    expect(findRegistrarUrl('', registrars)).toBeNull();
    expect(findRegistrarUrl(null, registrars)).toBeNull();
    expect(findRegistrarUrl(undefined, registrars)).toBeNull();
    expect(findRegistrarUrl('Unknown Registrar', registrars)).toBeNull();
  });

  it('matches partial labels', () => {
    expect(findRegistrarUrl('Link Intime Pvt', registrars)?.url).toBe('https://linkintime.example');
    expect(findRegistrarUrl('KFin', registrars)?.url).toBe('https://kfin.example');
  });
});
