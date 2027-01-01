import type { AnalyticsPayload, DashboardPayload, DeskBundle, HealthPayload, HistorySnapshot, MetaPayload, TrackRecordEntry } from './types';
import {
  PAGES_FALLBACK_BASE,
  RAW_GITHUB_BASE,
  SUPPORTED_SCHEMA_MAJOR,
  getCustomDataBaseUrl
} from './config';
import { loadLastGoodSnapshot, saveLastGoodSnapshot } from '../utils/storageGuard';

export { SUPPORTED_SCHEMA_MAJOR };

/**
 * Build ordered JSON feed candidates:
 *   - Custom data base (optional future private-repo KV/Worker bridge)
 *   - Local `./` first on dev servers only (on Cloudflare Pages, `dist/` has no `docs/*.json`)
 *   - Raw GitHub main (freshest live feed written by Actions)
 *   - GitHub Pages mirror (independent CDN fallback)
 */
function getDataCandidates(file: string, stamp: number): string[] {
  const customBase = getCustomDataBaseUrl();
  const isLocal =
    typeof window !== 'undefined' &&
    ['localhost', '127.0.0.1'].includes(window.location.hostname);
  const urls: string[] = [];
  if (customBase) urls.push(`${customBase}/${file}?v=${stamp}`);
  if (isLocal) {
    urls.push(`./${file}?v=${stamp}`);
  }
  urls.push(`${RAW_GITHUB_BASE}/${file}?v=${stamp}`);
  urls.push(`${PAGES_FALLBACK_BASE}/${file}?v=${stamp}`);
  if (!isLocal) {
    urls.push(`./${file}?v=${stamp}`);
  }
  return urls;
}

export function isEveningAllotmentIst(now: Date = new Date()): boolean {
  try {
    const parts = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      hour12: false
    }).formatToParts(now);
    const hr = parseInt(parts.find((p) => p.type === 'hour')?.value || '0', 10);
    return hr >= 18;
  } catch {
    return false;
  }
}

export function validateSchemaVersion(data: DashboardPayload | null): string | null {
  if (!data || !Array.isArray(data.ipos)) {
    return 'Invalid data.json structure — unable to parse IPO list.';
  }
  const sv = String(data.schema_version || '');
  if (sv && !sv.startsWith(`${SUPPORTED_SCHEMA_MAJOR}.`)) {
    return `Schema version ${sv} differs from supported v${SUPPORTED_SCHEMA_MAJOR}.x.`;
  }
  return null;
}

const FETCH_TIMEOUT_MS = 8000;
const RETRY_DELAYS_MS = [250, 700];
let inFlightBundle: Promise<DeskBundle> | null = null;

function isValidDashboard(v: unknown): v is DashboardPayload {
  return Boolean(v && typeof v === 'object' && Array.isArray((v as DashboardPayload).ipos));
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchUrlWithRetry(url: string): Promise<Response | null> {
  for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt++) {
    const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS) : null;
    try {
      const resp = await fetch(url, { cache: 'no-store', signal: ctrl?.signal });
      if (resp.ok) return resp;
      if (resp.status === 404 || resp.status === 403) return null;
    } catch {
      // Transient timeout / network blip — retry with short exponential backoff.
    } finally {
      if (timer) clearTimeout(timer);
    }
    if (attempt < RETRY_DELAYS_MS.length) {
      await sleep(RETRY_DELAYS_MS[attempt]);
    }
  }
  return null;
}

async function fetchJsonWithMeta<T>(
  file: string,
  isValid?: (val: unknown) => boolean
): Promise<{ data: T | null; swCache: string }> {
  const stamp = Date.now();
  const candidates = getDataCandidates(file, stamp);
  for (const url of candidates) {
    try {
      const resp = await fetchUrlWithRetry(url);
      if (!resp) continue;
      // Skip Cloudflare/SPA HTML fallbacks (text/html served with 200 OK for missing local files).
      const ctype = (resp.headers.get('content-type') || '').toLowerCase();
      if (ctype.includes('text/html')) continue;
      const text = await resp.text();
      if (text.trimStart().startsWith('<')) continue;
      const parsed = JSON.parse(text) as T;
      if (isValid && !isValid(parsed)) continue;
      // Read either header so both legacy `docs/sw.js` and `web/public/sw.js` signal stale offline fallbacks.
      const swCache = resp.headers.get('X-WeLoveIPO-Cache') || resp.headers.get('X-SW-Cache') || '';
      return { data: parsed, swCache };
    } catch {
      // try next candidate
    }
  }
  return { data: null, swCache: 'offline' };
}

async function fetchJson<T>(file: string, isValid?: (val: unknown) => boolean): Promise<T | null> {
  const res = await fetchJsonWithMeta<T>(file, isValid);
  return res.data;
}

export async function loadDeskBundle(): Promise<DeskBundle> {
  // Coalesce overlapping refreshes (visibilitychange + timer + online) into one shared fetch.
  if (inFlightBundle) return inFlightBundle;
  inFlightBundle = (async () => {
    const settled = await Promise.allSettled([
      fetchJsonWithMeta<DashboardPayload>(
        'data.json',
        (v) => Boolean(v && typeof v === 'object' && Array.isArray((v as DashboardPayload).ipos))
      ),
      fetchJson<MetaPayload>('meta.json', (v) => Boolean(v && typeof v === 'object' && !Array.isArray(v))),
      fetchJson<HistorySnapshot[]>('history.json', (v) => Array.isArray(v)),
      fetchJson<AnalyticsPayload>('analytics.json', (v) => Boolean(v && typeof v === 'object' && !Array.isArray(v))),
      fetchJson<HealthPayload>('health.json', (v) => Boolean(v && typeof v === 'object' && !Array.isArray(v))),
      fetchJson<TrackRecordEntry[]>('track_record.json', (v) => Array.isArray(v))
    ]);

    const dataRes = settled[0].status === 'fulfilled' ? settled[0].value : { data: null, swCache: 'offline' };
    const meta = settled[1].status === 'fulfilled' ? settled[1].value : null;
    const history = settled[2].status === 'fulfilled' ? settled[2].value : null;
    const analytics = settled[3].status === 'fulfilled' ? settled[3].value : null;
    const health = settled[4].status === 'fulfilled' ? settled[4].value : null;
    const trackRecord = settled[5].status === 'fulfilled' ? settled[5].value : null;

    let data = dataRes.data;
    let swCache = dataRes.swCache;
    if (data && isValidDashboard(data)) {
      saveLastGoodSnapshot(data);
    } else {
      const fallback = loadLastGoodSnapshot<DashboardPayload>(isValidDashboard);
      if (fallback) {
        data = fallback;
        swCache = 'stale';
      }
    }
    const schemaWarn = validateSchemaVersion(data);
    if (!data || !Array.isArray(data.ipos)) {
      throw new Error(schemaWarn || 'Data refreshing — unable to reach live feed right now.');
    }
    return {
      data,
      meta,
      history: Array.isArray(history) ? history : [],
      analytics,
      health,
      trackRecord: Array.isArray(trackRecord) ? trackRecord : [],
      schemaWarn,
      swCache
    };
  })().finally(() => {
    inFlightBundle = null;
  });
  return inFlightBundle;
}

export function parseNum(v: unknown): number {
  if (typeof v === 'number') return Number.isFinite(v) ? v : 0;
  const m = String(v ?? '').replace(/,/g, '').match(/-?\d+(?:\.\d+)?/);
  return m ? parseFloat(m[0]) : 0;
}

export function formatAgeIst(
  lastUpdatedStr: string | undefined,
  nowMs: number = Date.now()
): { label: string; level: 'fresh' | 'warn' | 'stale' } {
  if (!lastUpdatedStr) return { label: 'Sync pending', level: 'stale' };
  const parsed = Date.parse(lastUpdatedStr.replace(' IST', ' GMT+0530'));
  if (!Number.isFinite(parsed)) return { label: 'Sync pending', level: 'stale' };
  const mins = Math.max(0, Math.floor((nowMs - parsed) / 60000));
  const label = mins < 60 ? `${mins}m ago` : `${Math.floor(mins / 60)}h ${mins % 60}m ago`;
  if (mins > 90) return { label, level: 'stale' };
  if (mins > 35) return { label, level: 'warn' };
  return { label, level: 'fresh' };
}

export function downloadPngCard(name: string, board: string, verdict: string, score: string, accent: string, stats: Array<[string, string]>, updatedIst: string): void {
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1080;
  const ctx = c.getContext('2d');
  if (!ctx) return;

  const bg = ctx.createRadialGradient(540, 80, 60, 540, 540, 820);
  bg.addColorStop(0, '#10352a');
  bg.addColorStop(1, '#07090d');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1080, 1080);
  ctx.strokeStyle = 'rgba(255,255,255,0.12)';
  ctx.lineWidth = 3;
  ctx.strokeRect(48, 48, 984, 984);

  ctx.fillStyle = '#10b981';
  ctx.font = 'bold 28px sans-serif';
  ctx.fillText('WELOVEIPO · DECISION CARD', 96, 128);
  ctx.fillStyle = '#94a3b8';
  ctx.font = '24px sans-serif';
  ctx.fillText(`${board} · ${updatedIst}`, 96, 168);

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 62px sans-serif';
  ctx.fillText(name.slice(0, 26), 96, 290);

  ctx.fillStyle = accent;
  ctx.font = 'bold 40px sans-serif';
  ctx.fillText(`${verdict}  ·  ${score}`, 96, 365);

  stats.slice(0, 6).forEach(([lbl, val], idx) => {
    const x = 96 + (idx % 2) * 460;
    const y = 470 + Math.floor(idx / 2) * 150;
    ctx.fillStyle = 'rgba(255,255,255,0.05)';
    ctx.fillRect(x, y, 420, 120);
    ctx.fillStyle = '#94a3b8';
    ctx.font = 'bold 20px sans-serif';
    ctx.fillText(lbl, x + 28, y + 42);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 34px monospace';
    ctx.fillText(String(val).slice(0, 18), x + 28, y + 90);
  });

  ctx.fillStyle = '#64748b';
  ctx.font = '22px sans-serif';
  ctx.fillText('Educational research only — not SEBI advice. GMP is unofficial.', 96, 980);

  const a = document.createElement('a');
  a.download = `ipo-desk-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.png`;
  a.href = c.toDataURL('image/png');
  a.click();
}
