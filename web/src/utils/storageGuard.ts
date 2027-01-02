/** Guard browser storage reads, validate saved schemas, and repair only known malformed records. */
import { debugLog } from './debugLog';

const MAX_SNAPSHOT_BYTES = 350_000;
const LAST_GOOD_KEY = 'weloveipo_last_good_data';
const SNAPSHOT_VERSION = 1;
const SNAPSHOT_DATASETS = [
  'data.json',
  'meta.json',
  'history.json',
  'analytics.json',
  'health.json',
  'track_record.json'
];

export interface SnapshotMetadata {
  fetchedAt: number;
  schemaVersion: string | null;
  source: string;
}

export interface LastGoodSnapshot<T> extends SnapshotMetadata {
  data: T;
}

function snapshotStorageKey(dataset: string): string {
  if (dataset === 'data.json') return LAST_GOOD_KEY;
  const safeDataset = dataset.replace(/[^a-z0-9_-]/gi, '_');
  return `${LAST_GOOD_KEY}_${safeDataset}`;
}

let storageFailureReported = false;

function reportStorageFailure(): void {
  if (storageFailureReported) return;
  storageFailureReported = true;
  debugLog.warn('storage.unavailable', { operation: 'access' });
}

/** Read one key without exposing browser privacy-mode exceptions to callers. */
export function safeGetStorage(key: string): string | null {
  if (typeof window === 'undefined') return null;
  try {
    return window.localStorage.getItem(key);
  } catch (error) {
    reportStorageFailure();
    debugLog.debug('storage.read_failed', { key, error });
    return null;
  }
}

/** Store one value and return whether the browser accepted the write. */
export function safeSetStorage(key: string, value: string): boolean {
  if (typeof window === 'undefined') return false;
  try {
    window.localStorage.setItem(key, value);
    return true;
  } catch (error) {
    reportStorageFailure();
    const name = error instanceof Error ? error.name : 'StorageError';
    debugLog.warn('storage.write_failed', { key, reason: /quota/i.test(name) ? 'quota' : 'blocked' });
    return false;
  }
}

/** Remove one key while containing browser storage access failures. */
export function safeRemoveStorage(key: string): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(key);
  } catch (error) {
    reportStorageFailure();
    debugLog.debug('storage.remove_failed', { key, error });
  }
}

/** Load, validate, and repair a bounded string-list preference. */
export function readStringArray(key: string, maxItems = 25): string[] {
  const raw = safeGetStorage(key);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      safeSetStorage(key, '[]');
      debugLog.info('storage.list_schema_repaired', { key });
      return [];
    }
    const clean = parsed
      .filter((x): x is string => typeof x === 'string' && x.trim().length > 0 && x.length <= 120)
      .slice(0, maxItems);
    if (clean.length !== parsed.length) {
      safeSetStorage(key, JSON.stringify(clean));
      debugLog.info('storage.list_entries_repaired', { key, removed: parsed.length - clean.length });
    }
    return clean;
  } catch {
    safeSetStorage(key, '[]');
    debugLog.warn('storage.list_json_invalid', { key });
    return [];
  }
}

/** Persist a validated last-known-good feed snapshot within the configured size bound. */
export function saveLastGoodSnapshot<T>(dataset: string, payload: T, metadata: SnapshotMetadata): boolean {
  try {
    if (!Number.isFinite(metadata.fetchedAt) || metadata.fetchedAt <= 0 || !metadata.source) return false;
    const json = JSON.stringify({ version: SNAPSHOT_VERSION, ...metadata, data: payload });
    if (json.length <= MAX_SNAPSHOT_BYTES) {
      return safeSetStorage(snapshotStorageKey(dataset), json);
    }
    debugLog.warn('cache.snapshot_oversize', { dataset, sizeBytes: json.length });
  } catch (error) {
    debugLog.warn('cache.snapshot_serialize_failed', { dataset, error });
    return false;
  }
  return false;
}

/** Load a feed snapshot, deleting only records that fail schema or provenance validation. */
export function loadLastGoodSnapshot<T>(
  dataset: string,
  validator: (v: unknown) => v is T
): LastGoodSnapshot<T> | null {
  const key = snapshotStorageKey(dataset);
  const raw = safeGetStorage(key);
  if (!raw) {
    debugLog.debug('cache.snapshot_miss', { dataset });
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as {
      version?: number;
      fetchedAt?: number;
      savedAt?: number;
      source?: string;
      schemaVersion?: string | null;
      data?: unknown;
      payload?: unknown;
    };
    const snapshotData = parsed?.version === SNAPSHOT_VERSION ? parsed.data : parsed?.payload;
    if (parsed && validator(snapshotData)) {
      if (parsed.version === SNAPSHOT_VERSION) {
        if (!Number.isFinite(parsed.fetchedAt) || (parsed.fetchedAt as number) <= 0 || !parsed.source) {
          safeRemoveStorage(key);
          debugLog.warn('cache.snapshot_provenance_invalid', { dataset });
          return null;
        }
        debugLog.debug('cache.snapshot_hit', { dataset });
        return {
          data: snapshotData,
          fetchedAt: parsed.fetchedAt as number,
          source: parsed.source,
          schemaVersion: typeof parsed.schemaVersion === 'string' ? parsed.schemaVersion : null
        };
      }
      if (dataset === 'data.json' && parsed.version === undefined) {
        // Why: Retain only the original dashboard snapshot shape during the one supported legacy migration.
        return {
          data: snapshotData,
          fetchedAt: Number.isFinite(parsed.savedAt) ? parsed.savedAt as number : 0,
          source: 'legacy browser snapshot',
          schemaVersion: null
        };
      }
    }
    safeRemoveStorage(key);
    debugLog.warn('cache.snapshot_schema_invalid', { dataset });
  } catch {
    safeRemoveStorage(key);
    debugLog.warn('cache.snapshot_json_invalid', { dataset });
  }
  return null;
}

/** Repair known app preferences and feed snapshots without touching diary or game progress. */
export function sanitizeAllStorage(): { repaired: number; keys: string[] } {
  const repairedKeys: string[] = [];
  if (typeof window === 'undefined') return { repaired: 0, keys: [] };

  const theme = safeGetStorage('weloveipo_theme');
  if (theme !== null && theme !== 'dark' && theme !== 'light') {
    safeSetStorage('weloveipo_theme', 'dark');
    repairedKeys.push('weloveipo_theme');
  }

  const lang = safeGetStorage('weloveipo_lang');
  if (lang !== null && lang !== 'en' && lang !== 'te' && lang !== 'hi') {
    safeSetStorage('weloveipo_lang', 'en');
    repairedKeys.push('weloveipo_lang');
  }

  for (const listKey of ['tracked_ipos', 'compare_ipos']) {
    const raw = safeGetStorage(listKey);
    if (raw !== null) {
      try {
        const parsed = JSON.parse(raw);
        if (!Array.isArray(parsed)) {
          safeSetStorage(listKey, '[]');
          repairedKeys.push(listKey);
        }
      } catch {
        safeSetStorage(listKey, '[]');
        repairedKeys.push(listKey);
      }
    }
  }

  for (const key of SNAPSHOT_DATASETS.map(snapshotStorageKey)) {
    const raw = safeGetStorage(key);
    if (raw === null) continue;
    try {
      const parsed = JSON.parse(raw) as {
        version?: number;
        fetchedAt?: number;
        savedAt?: number;
        source?: string;
        payload?: unknown;
      };
      const isCurrent = parsed?.version === SNAPSHOT_VERSION
        && Number.isFinite(parsed.fetchedAt)
        && (parsed.fetchedAt as number) > 0
        && Boolean(parsed.source)
        && Object.prototype.hasOwnProperty.call(parsed, 'data');
      const isLegacy = key === LAST_GOOD_KEY
        && parsed?.version === undefined
        && Object.prototype.hasOwnProperty.call(parsed || {}, 'payload');
      if (!isCurrent && !isLegacy) {
        safeRemoveStorage(key);
        repairedKeys.push(key);
      }
    } catch {
      safeRemoveStorage(key);
      repairedKeys.push(key);
    }
  }

  if (repairedKeys.length) debugLog.info('storage.records_repaired', { repaired: repairedKeys.length });
  return { repaired: repairedKeys.length, keys: repairedKeys };
}

/** Estimate current browser storage usage without reading values outside this module. */
export function getStorageHealth(): { ok: boolean; usedKb: number; keyCount: number } {
  if (typeof window === 'undefined') return { ok: true, usedKb: 0, keyCount: 0 };
  try {
    let bytes = 0;
    const count = window.localStorage.length;
    for (let i = 0; i < count; i++) {
      const k = window.localStorage.key(i) || '';
      const v = window.localStorage.getItem(k) || '';
      bytes += (k.length + v.length) * 2;
    }
    return { ok: true, usedKb: Math.round((bytes / 1024) * 10) / 10, keyCount: count };
  } catch (error) {
    debugLog.warn('storage.health_unavailable', { error });
    return { ok: false, usedKb: 0, keyCount: 0 };
  }
}

/** Remove malformed feed snapshots only; valid snapshots, diary data, and game progress remain untouched. */
export function resetBrokenSnapshotsOnly(): { removed: string[]; error?: string } {
  if (typeof window === 'undefined') return { removed: [] };
  if (!getStorageHealth().ok) return { removed: [], error: 'Browser storage is unavailable.' };

  const keys = SNAPSHOT_DATASETS.map(snapshotStorageKey);
  const present = new Set(keys.filter((key) => safeGetStorage(key) !== null));
  for (const dataset of SNAPSHOT_DATASETS) {
    loadLastGoodSnapshot(dataset, (value): value is unknown => {
      if (dataset === 'history.json' || dataset === 'track_record.json') return Array.isArray(value);
      if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
      return dataset !== 'data.json' || Array.isArray((value as { ipos?: unknown }).ipos);
    });
  }

  const removed = [...present].filter((key) => safeGetStorage(key) === null);
  if (removed.length) debugLog.info('cache.broken_snapshots_reset', { removed: removed.length });
  return { removed };
}
