/** Validate and persist the user's IPO diary in localStorage without transmitting personal entries. */
import { debugLog } from './debugLog';
import { safeGetStorage, safeSetStorage } from './storageGuard';

export type DiaryStatus = 'Applied' | 'Allotted' | 'Not Allotted' | 'Exited' | 'Holding';

export interface DiaryEntry {
  id: string;
  name: string;
  pans: number;
  amountBlocked: number;
  status: DiaryStatus;
  realizedPnl: number;
  loggedAt: string;
}

const KEY = 'weloveipo_diary_v1';
const VALID_STATUSES = new Set<DiaryStatus>(['Applied', 'Allotted', 'Not Allotted', 'Exited', 'Holding']);

/** Sanitize one untrusted diary record, clamping invalid numbers without changing valid entries. */
export function sanitizeDiaryEntry(raw: unknown): DiaryEntry | null {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const r = raw as Record<string, unknown>;
  const name = typeof r.name === 'string' ? r.name.trim().slice(0, 80) : '';
  if (!name) return null;
  const pansNum = Number(r.pans);
  const amtNum = Number(r.amountBlocked);
  const pnlNum = Number(r.realizedPnl);
  const status = VALID_STATUSES.has(r.status as DiaryStatus) ? (r.status as DiaryStatus) : 'Applied';
  return {
    id: typeof r.id === 'string' && r.id ? r.id.slice(0, 40) : `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    name,
    pans: Number.isFinite(pansNum) ? Math.max(1, Math.min(20, Math.round(pansNum))) : 1,
    amountBlocked: Number.isFinite(amtNum) ? Math.max(0, Math.round(amtNum)) : 0,
    status,
    realizedPnl: Number.isFinite(pnlNum) ? Math.round(pnlNum) : 0,
    loggedAt: typeof r.loggedAt === 'string' ? r.loggedAt.slice(0, 24) : ''
  };
}

/** Load the local diary and repair malformed or outdated entries without logging their contents. */
export function loadDiary(): DiaryEntry[] {
  const rawValue = safeGetStorage(KEY);
  if (rawValue === null) return [];
  try {
    const raw: unknown = JSON.parse(rawValue);
    if (!Array.isArray(raw)) {
      safeSetStorage(KEY, '[]');
      debugLog.warn('storage.diary_schema_invalid', { store: 'diary' });
      return [];
    }
    const clean = raw.map(sanitizeDiaryEntry).filter((x): x is DiaryEntry => x !== null);
    if (clean.length !== raw.length) {
      safeSetStorage(KEY, JSON.stringify(clean));
      debugLog.info('storage.diary_entries_repaired', { removed: raw.length - clean.length });
    }
    return clean;
  } catch {
    safeSetStorage(KEY, '[]');
    debugLog.warn('storage.diary_json_invalid', { store: 'diary' });
    return [];
  }
}

/** Persist diary entries using the guarded browser-storage writer. */
export function saveDiary(entries: DiaryEntry[]): void {
  safeSetStorage(KEY, JSON.stringify(entries));
}

/** Summarize application outcomes from the supplied diary entries. */
export function summarizeDiary(entries: DiaryEntry[]): {
  applied: number;
  allotted: number;
  hitRatePct: number;
  netPnl: number;
} {
  const applied = entries.length;
  const allotted = entries.filter((e) => ['Allotted', 'Exited', 'Holding'].includes(e.status)).length;
  const hitRatePct = applied > 0 ? Math.round((allotted / applied) * 100) : 0;
  const netPnl = entries.reduce((sum, e) => sum + Number(e.realizedPnl || 0), 0);
  return { applied, allotted, hitRatePct, netPnl };
}
