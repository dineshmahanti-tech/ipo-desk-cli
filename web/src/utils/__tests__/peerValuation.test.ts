import { describe, expect, it } from 'vitest';
import type { IpoEntry } from '../../lib/types';
import { computePeerValuation } from '../peerValuation';

const ipo = (overrides: Record<string, unknown>): IpoEntry => ({ name: 'Peer IPO', ...overrides }) as unknown as IpoEntry;
const labels = (entry: IpoEntry) => computePeerValuation(entry).map((callout) => callout.label);
const calloutFor = (entry: IpoEntry, title: string) =>
  computePeerValuation(entry).find((callout) => callout.title === title);

describe('computePeerValuation thresholds', () => {
  it('classifies P/E at the 25x and 40x boundaries', () => {
    expect(calloutFor(ipo({ pe_ratio: 25 }), 'P/E valuation')?.label).toBe('Good');
    expect(calloutFor(ipo({ pe_ratio: 25.01 }), 'P/E valuation')?.label).toBe('Catch');
    expect(calloutFor(ipo({ pe_ratio: 40 }), 'P/E valuation')?.label).toBe('Catch');
    expect(calloutFor(ipo({ pe_ratio: 40.01 }), 'P/E valuation')?.label).toBe('Red Flag');
    expect(calloutFor(ipo({ pe: 18.5 }), 'P/E valuation')?.label).toBe('Good');
  });

  it('classifies OFS at the 50% and 80% boundaries', () => {
    expect(calloutFor(ipo({ ofs_pct: 49.99 }), 'OFS share')?.label).toBe('Good');
    expect(calloutFor(ipo({ ofs_pct: 50 }), 'OFS share')?.label).toBe('Catch');
    expect(calloutFor(ipo({ ofs_pct: 80 }), 'OFS share')?.label).toBe('Red Flag');
  });

  it('classifies ROE at the 10% and 15% boundaries', () => {
    expect(calloutFor(ipo({ roe: 15 }), 'ROE')?.label).toBe('Good');
    expect(calloutFor(ipo({ roe: 10 }), 'ROE')?.label).toBe('Catch');
    expect(calloutFor(ipo({ roe: 9.99 }), 'ROE')?.label).toBe('Red Flag');
  });

  it('classifies debt-to-equity at the 0.5x and 1.0x boundaries', () => {
    expect(calloutFor(ipo({ debt_to_equity: 0.5 }), 'Debt-to-equity')?.label).toBe('Good');
    expect(calloutFor(ipo({ debt_to_equity: 1 }), 'Debt-to-equity')?.label).toBe('Catch');
    expect(calloutFor(ipo({ debt_to_equity: 1.01 }), 'Debt-to-equity')?.label).toBe('Red Flag');
  });

  it('classifies pre-IPO profit jumps at the 50% and 100% boundaries', () => {
    expect(calloutFor(ipo({ pre_ipo_profit_jump_pct: 49.99 }), 'Pre-IPO profit jump')?.label).toBe('Good');
    expect(calloutFor(ipo({ pre_ipo_profit_jump_pct: 50 }), 'Pre-IPO profit jump')?.label).toBe('Catch');
    expect(calloutFor(ipo({ pre_ipo_profit_jump_pct: 100 }), 'Pre-IPO profit jump')?.label).toBe('Red Flag');
  });

  it('parses numeric strings with commas', () => {
    expect(calloutFor(ipo({ pe_ratio: '1,200' }), 'P/E valuation')?.label).toBe('Red Flag');
  });

  it('omits NaN, Infinity, empty, and non-numeric metrics', () => {
    const entry = ipo({
      pe_ratio: Number.NaN,
      ofs_pct: Number.POSITIVE_INFINITY,
      roe: 'abc',
      debt_to_equity: '',
      pre_ipo_profit_jump_pct: null
    });
    const callouts = computePeerValuation(entry);
    expect(callouts).toHaveLength(1);
    expect(callouts[0]).toMatchObject({ label: 'Catch', title: 'Peer data unavailable' });
  });

  it('returns only the callouts for available metrics', () => {
    expect(labels(ipo({ roe: 20 }))).toEqual(['Good']);
    expect(computePeerValuation(ipo({ pe_ratio: 30 }))).toHaveLength(1);
  });
});
