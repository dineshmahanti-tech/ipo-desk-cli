import { describe, expect, it } from 'vitest';
import { formatIstDate, formatIstTimestamp, parseExplicitIpoDate } from '../../lib/ipoDates';

describe('parseExplicitIpoDate', () => {
  it('parses ISO calendar dates', () => {
    const parsed = parseExplicitIpoDate('2027-01-05');
    expect(parsed?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
    expect(parseExplicitIpoDate('2027-1-5')?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
    expect(parseExplicitIpoDate('2027-01-05T09:30:00+05:30')?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
  });

  it('parses textual dates and strips a Today prefix', () => {
    expect(parseExplicitIpoDate('05 Jan 2027')?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
    expect(parseExplicitIpoDate('5 January 2027')?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
    expect(parseExplicitIpoDate('Today, 05 Jan 2027')?.toISOString()).toBe('2027-01-05T00:00:00.000Z');
  });

  it('returns null for missing or TBA-like values', () => {
    expect(parseExplicitIpoDate(null)).toBeNull();
    expect(parseExplicitIpoDate(undefined)).toBeNull();
    expect(parseExplicitIpoDate('')).toBeNull();
    expect(parseExplicitIpoDate('   ')).toBeNull();
    expect(parseExplicitIpoDate('TBA')).toBeNull();
    expect(parseExplicitIpoDate('tbd')).toBeNull();
    expect(parseExplicitIpoDate('n/a')).toBeNull();
    expect(parseExplicitIpoDate('pending')).toBeNull();
    expect(parseExplicitIpoDate('unknown')).toBeNull();
    expect(parseExplicitIpoDate('not a date')).toBeNull();
  });

  it('rejects impossible calendar dates', () => {
    expect(parseExplicitIpoDate('2027-02-31')).toBeNull();
    expect(parseExplicitIpoDate('31 Feb 2027')).toBeNull();
    expect(parseExplicitIpoDate('2027-13-01')).toBeNull();
  });
});

describe('IST formatting', () => {
  it('formats timestamps in IST with the +05:30 offset', () => {
    expect(formatIstTimestamp(new Date('2027-01-01T20:00:00Z'))).toBe('2027-01-02T01:30:00+05:30');
    expect(formatIstTimestamp(new Date('2027-01-01T18:29:59Z'))).toBe('2027-01-01T23:59:59+05:30');
  });

  it('formats calendar dates relative to IST', () => {
    const formatted = formatIstDate(new Date('2027-01-01T20:00:00Z'));
    expect(formatted).toContain('2027');
    expect(formatted).toContain('02');
    expect(formatted).toContain('Jan');
  });
});
