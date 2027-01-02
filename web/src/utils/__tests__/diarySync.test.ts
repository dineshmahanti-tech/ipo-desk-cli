import { describe, expect, it } from 'vitest';
import type { DiaryEntry } from '../ipoDiaryStore';
import { sanitizeDiaryEntry } from '../ipoDiaryStore';
import {
  createDiarySyncPayload,
  decodeDiarySyncPayload,
  encodeDiarySyncPayload,
  previewDiaryMerge
} from '../diarySync';

const entry = (overrides: Record<string, unknown> = {}): DiaryEntry =>
  ({
    id: 'e1',
    name: 'Test IPO',
    pans: 2,
    amountBlocked: 300000,
    status: 'Applied',
    realizedPnl: 0,
    loggedAt: '2027-01-05T10:00:00+05:30',
    ...overrides
  }) as DiaryEntry;

describe('diary sync payload encoding', () => {
  it('round-trips an empty diary', () => {
    const payload = createDiarySyncPayload([], '2027-01-05T10:00:00+05:30');
    expect(payload.entries).toEqual([]);
    const decoded = decodeDiarySyncPayload(encodeDiarySyncPayload(payload));
    expect(decoded).toEqual(payload);
  });

  it('round-trips unicode entries and filters invalid records', () => {
    const payload = createDiarySyncPayload(
      [entry({ id: 'a', name: 'Šrí IPO ₹' }), { id: 'bad', name: '   ' } as unknown as DiaryEntry],
      '2027-01-05T10:00:00+05:30'
    );
    expect(payload.entries).toHaveLength(1);
    const decoded = decodeDiarySyncPayload(encodeDiarySyncPayload(payload));
    expect(decoded?.entries[0].name).toBe('Šrí IPO ₹');
  });

  it('rejects malformed sync strings', () => {
    expect(decodeDiarySyncPayload('not-a-payload')).toBeNull();
    expect(decodeDiarySyncPayload('')).toBeNull();
    expect(decodeDiarySyncPayload('WLIPO1:')).toBeNull();
    expect(decodeDiarySyncPayload('WLIPO1:!!!notbase64!!!')).toBeNull();
    expect(decodeDiarySyncPayload(`WLIPO1:${btoa('{"schema":"other"}')}`)).toBeNull();
    expect(decodeDiarySyncPayload(`WLIPO1:${btoa('[]')}`)).toBeNull();
    expect(decodeDiarySyncPayload(`WLIPO1:${btoa('"text"')}`)).toBeNull();
  });

  it('rejects wrong schema, version, or non-array entries', () => {
    const encodeRaw = (value: unknown) => `WLIPO1:${btoa(JSON.stringify(value))}`;
    expect(decodeDiarySyncPayload(encodeRaw({ schema: 'wrong', version: 1, entries: [] }))).toBeNull();
    expect(decodeDiarySyncPayload(encodeRaw({ schema: 'weloveipo-diary-sync', version: 2, entries: [] }))).toBeNull();
    expect(decodeDiarySyncPayload(encodeRaw({ schema: 'weloveipo-diary-sync', version: 1, entries: 'no' }))).toBeNull();
  });

  it('sanitizes decoded entry fields and truncates exportedAtIst', () => {
    const longDate = 'x'.repeat(64);
    const encoded = `WLIPO1:${btoa(
      JSON.stringify({
        schema: 'weloveipo-diary-sync',
        version: 1,
        exportedAtIst: longDate,
        entries: [{ id: 'z', name: '  OK IPO  ', pans: 999, amountBlocked: -50, status: 'Bogus', realizedPnl: Number.NaN }]
      })
    )}`;
    const decoded = decodeDiarySyncPayload(encoded);
    expect(decoded?.exportedAtIst).toHaveLength(32);
    expect(decoded?.entries[0]).toMatchObject({
      id: 'z',
      name: 'OK IPO',
      pans: 20,
      amountBlocked: 0,
      status: 'Applied',
      realizedPnl: 0
    });

    const encodedBadDate = `WLIPO1:${btoa(
      JSON.stringify({ schema: 'weloveipo-diary-sync', version: 1, exportedAtIst: 123, entries: [] })
    )}`;
    expect(decodeDiarySyncPayload(encodedBadDate)?.exportedAtIst).toBe('Unavailable');
  });
});

describe('previewDiaryMerge', () => {
  it('returns all incoming entries when existing diary is empty', () => {
    const result = previewDiaryMerge([], [entry({ id: 'a' }), entry({ id: 'b' })]);
    expect(result.newEntries.map((item) => item.id)).toEqual(['a', 'b']);
    expect(result.duplicateIds).toBe(0);
  });

  it('counts existing and duplicate incoming ids without adding them', () => {
    const result = previewDiaryMerge(
      [entry({ id: 'existing' })],
      [entry({ id: 'existing' }), entry({ id: 'new-1' }), entry({ id: 'new-1' }), entry({ id: 'new-2' })]
    );
    expect(result.newEntries.map((item) => item.id)).toEqual(['new-1', 'new-2']);
    expect(result.duplicateIds).toBe(2);
  });

  it('handles empty incoming list', () => {
    expect(previewDiaryMerge([entry()], [])).toEqual({ newEntries: [], duplicateIds: 0 });
  });
});

describe('sanitizeDiaryEntry edge cases', () => {
  it('rejects non-objects and blank names', () => {
    expect(sanitizeDiaryEntry(null)).toBeNull();
    expect(sanitizeDiaryEntry([])).toBeNull();
    expect(sanitizeDiaryEntry({ name: '   ' })).toBeNull();
  });

  it('clamps numeric fields and preserves valid values', () => {
    const clean = sanitizeDiaryEntry({
      id: 'id-1',
      name: 'A'.repeat(120),
      pans: 0,
      amountBlocked: Number.POSITIVE_INFINITY,
      status: 'Allotted',
      realizedPnl: -12.6,
      loggedAt: 'x'.repeat(40)
    });
    expect(clean).not.toBeNull();
    expect(clean?.name).toHaveLength(80);
    expect(clean?.pans).toBe(1);
    expect(clean?.amountBlocked).toBe(0);
    expect(clean?.realizedPnl).toBe(-13);
    expect(clean?.status).toBe('Allotted');
    expect(clean?.loggedAt).toHaveLength(24);
    expect(clean?.id).toBe('id-1');
  });
});
