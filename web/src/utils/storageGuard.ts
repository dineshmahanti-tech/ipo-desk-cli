/* Safe localStorage schema guard & auto-repair utilities for WeLoveIPO. */

const MAX_SNAPSHOT_BYTES = 350_000;
const LAST_GOOD_KEY = 'weloveipo_last_good_data';

export function safeGetStorage(key: string): string | null {
  if (typeof window === 'undefined') return null;
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function safeSetStorage(key: string, value: string): boolean {
  if (typeof window === 'undefined') return false;
  try {
    window.localStorage.setItem(key, value);
    return true;
  } catch {
    return false;
  }
}

export function safeRemoveStorage(key: string): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Ignore storage removal errors.
  }
}

export function readStringArray(key: string, maxItems = 25): string[] {
  const raw = safeGetStorage(key);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      safeSetStorage(key, '[]');
      return [];
    }
    const clean = parsed
      .filter((x): x is string => typeof x === 'string' && x.trim().length > 0 && x.length <= 120)
      .slice(0, maxItems);
    if (clean.length !== parsed.length) {
      safeSetStorage(key, JSON.stringify(clean));
    }
    return clean;
  } catch {
    safeSetStorage(key, '[]');
    return [];
  }
}

export function saveLastGoodSnapshot<T>(payload: T): void {
  try {
    const json = JSON.stringify({ savedAt: Date.now(), payload });
    if (json.length <= MAX_SNAPSHOT_BYTES) {
      safeSetStorage(LAST_GOOD_KEY, json);
    }
  } catch {
    // Skip oversized or unserializable payloads.
  }
}

export function loadLastGoodSnapshot<T>(validator: (v: unknown) => v is T): T | null {
  const raw = safeGetStorage(LAST_GOOD_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as { savedAt?: number; payload?: unknown };
    if (parsed && validator(parsed.payload)) {
      return parsed.payload;
    }
    safeRemoveStorage(LAST_GOOD_KEY);
  } catch {
    safeRemoveStorage(LAST_GOOD_KEY);
  }
  return null;
}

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

  const lastGood = safeGetStorage(LAST_GOOD_KEY);
  if (lastGood !== null) {
    try {
      const parsed = JSON.parse(lastGood);
      if (!parsed || typeof parsed !== 'object') {
        safeRemoveStorage(LAST_GOOD_KEY);
        repairedKeys.push(LAST_GOOD_KEY);
      }
    } catch {
      safeRemoveStorage(LAST_GOOD_KEY);
      repairedKeys.push(LAST_GOOD_KEY);
    }
  }

  return { repaired: repairedKeys.length, keys: repairedKeys };
}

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
  } catch {
    return { ok: false, usedKb: 0, keyCount: 0 };
  }
}
