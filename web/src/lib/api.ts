/** Load live IPO feeds with bounded retries, explicit freshness, and last-known-good fallback. */
import type { AnalyticsPayload, DashboardPayload, DeskBundle, FeedFreshness, HealthPayload, HistorySnapshot, MetaPayload, TrackRecordEntry } from './types';
import {
  PAGES_FALLBACK_BASE,
  RAW_GITHUB_BASE,
  SUPPORTED_SCHEMA_MAJOR,
  getCustomDataBaseUrl
} from './config';
import { loadLastGoodSnapshot, saveLastGoodSnapshot } from '../utils/storageGuard';
import { createTraceId, debugLog } from '../utils/debugLog';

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

/** Determine whether the current IST wall clock is in the evening allotment window. */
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

/** Validate the dashboard payload's required shape and supported schema major. */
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
const MAX_RETRIES = 2;
const MAX_RETRY_DELAY_MS = 4000;
// Why: A stale snapshot is useful for offline reading but must not be presented as current feed data.
const SNAPSHOT_FRESH_TTL_MS = 45 * 60 * 1000;
let inFlightBundle: Promise<DeskBundle> | null = null;

function isValidDashboard(v: unknown): v is DashboardPayload {
  if (!v || typeof v !== 'object' || !Array.isArray((v as DashboardPayload).ipos)) return false;
  const payload = v as DashboardPayload;
  const version = String(payload.schema_version || '');
  return (!version || version.startsWith(`${SUPPORTED_SCHEMA_MAJOR}.`))
    && payload.ipos.every((ipo) => Boolean(ipo && typeof ipo.name === 'string' && ipo.name.trim()));
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchUrlWithRetry(url: string, traceId: string): Promise<Response | null> {
  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS) : null;
    let retryDelay: number | null = null;
    try {
      const resp = await fetch(url, { cache: 'no-store', signal: ctrl?.signal });
      if (resp.ok) return resp;
      if (resp.status === 404 || resp.status === 403) return null;
      if (resp.status !== 429 && resp.status < 500) return null;
      if (attempt < MAX_RETRIES) {
        debugLog.debug('feed.retry_scheduled', { attempt: attempt + 1, status: resp.status }, { traceId });
        const retryAfter = resp.headers.get('Retry-After');
        const retryAfterSeconds = retryAfter ? Number(retryAfter) : NaN;
        const retryAfterDate = retryAfter ? Date.parse(retryAfter) : NaN;
        const serverDelay = Number.isFinite(retryAfterSeconds)
          ? retryAfterSeconds * 1000
          : Number.isFinite(retryAfterDate)
            ? retryAfterDate - Date.now()
            : NaN;
        // Why: Prefer the origin's bounded Retry-After window, then use jittered backoff to avoid synchronized retries.
        retryDelay = Number.isFinite(serverDelay)
          ? Math.min(MAX_RETRY_DELAY_MS, Math.max(0, serverDelay))
          : Math.min(MAX_RETRY_DELAY_MS, 500 * (2 ** attempt)) + Math.floor(Math.random() * 250);
      }
    } catch (error) {
      const timedOut = error instanceof Error && error.name === 'AbortError';
      debugLog.debug(timedOut ? 'feed.request_timeout' : 'feed.request_failed', { attempt: attempt + 1 }, { traceId });
      // Transient timeout / network blip — retry with short exponential backoff.
      if (attempt < MAX_RETRIES) {
        // Why: A short jitter keeps transient network recovery from creating a thundering herd.
        debugLog.debug('feed.retry_scheduled', { attempt: attempt + 1, reason: timedOut ? 'timeout' : 'network' }, { traceId });
        retryDelay = Math.min(MAX_RETRY_DELAY_MS, 500 * (2 ** attempt)) + Math.floor(Math.random() * 250);
      }
    } finally {
      if (timer) clearTimeout(timer);
    }
    if (retryDelay !== null) await sleep(retryDelay);
  }
  return null;
}

async function fetchJsonWithMeta<T>(
  file: string,
  isValid: ((val: unknown) => boolean) | undefined,
  traceId: string
): Promise<{ data: T | null; swCache: string; fetchedAt: number | null; source: string | null }> {
  const stamp = Date.now();
  const candidates = getDataCandidates(file, stamp);
  for (const [candidateIndex, url] of candidates.entries()) {
    try {
      const resp = await fetchUrlWithRetry(url, traceId);
      if (!resp) {
        debugLog.debug('feed.candidate_unavailable', { file, candidateIndex }, { traceId });
        continue;
      }
      // Skip Cloudflare/SPA HTML fallbacks (text/html served with 200 OK for missing local files).
      const ctype = (resp.headers.get('content-type') || '').toLowerCase();
      if (ctype.includes('text/html')) {
        debugLog.debug('feed.candidate_html_rejected', { file, candidateIndex }, { traceId });
        continue;
      }
      const text = await resp.text();
      if (text.trimStart().startsWith('<')) {
        debugLog.debug('feed.candidate_html_rejected', { file, candidateIndex }, { traceId });
        continue;
      }
      const parsed = JSON.parse(text) as T;
      if (isValid && !isValid(parsed)) {
        debugLog.debug('feed.candidate_schema_rejected', { file, candidateIndex }, { traceId });
        continue;
      }
      // Read either header so both legacy `docs/sw.js` and `web/public/sw.js` signal stale offline fallbacks.
      const swCache = resp.headers.get('X-WeLoveIPO-Cache') || resp.headers.get('X-SW-Cache') || '';
      const cacheTimestamp = Number(resp.headers.get('X-WeLoveIPO-Cached-At'));
      const fetchedAt = Number.isFinite(cacheTimestamp) && cacheTimestamp > 0 ? cacheTimestamp : Date.now();
      debugLog.debug('feed.candidate_loaded', {
        file,
        candidateIndex,
        ageMs: Math.max(0, Date.now() - fetchedAt)
      }, { traceId });
      return { data: parsed, swCache, fetchedAt, source: new URL(url).origin };
    } catch {
      debugLog.debug('feed.candidate_parse_failed', { file, candidateIndex }, { traceId });
      // try next candidate
    }
  }
  debugLog.debug('feed.live_candidates_exhausted', { file, candidateCount: candidates.length }, { traceId });
  return { data: null, swCache: 'offline', fetchedAt: null, source: null };
}

interface CachedFeed<T> {
  data: T | null;
  swCache: string;
  freshness: FeedFreshness;
}

async function loadJsonWithSnapshot<T>(
  file: string,
  isValid: (value: unknown) => value is T,
  traceId: string
): Promise<CachedFeed<T>> {
  const live = await fetchJsonWithMeta<T>(file, isValid, traceId);
  if (live.data !== null && live.fetchedAt !== null && live.source) {
    const payload = live.data as T & { schema_version?: unknown; status?: unknown; fetch_status?: unknown };
    const pipelineStale = payload.status === 'stale' || payload.fetch_status === 'failed';
    const cacheExpired = Date.now() - live.fetchedAt > SNAPSHOT_FRESH_TTL_MS;
    if (cacheExpired) debugLog.debug('cache.feed_ttl_expired', { file, ageMs: Date.now() - live.fetchedAt }, { traceId });
    const isServiceWorkerCache = live.swCache === 'stale';
    const status = isServiceWorkerCache
      ? (cacheExpired ? 'offline' : 'cached')
      : (pipelineStale ? 'cached' : 'live');

    if (!isServiceWorkerCache && !pipelineStale) {
      saveLastGoodSnapshot(file, live.data, {
        fetchedAt: live.fetchedAt,
        source: live.source,
        schemaVersion: typeof payload.schema_version === 'string' ? payload.schema_version : null
      });
    }
    debugLog.debug('feed.fallback_tier', {
      file,
      tier: status === 'live' ? 'live' : status === 'cached' ? 'cache' : 'snapshot',
      ageMs: Math.max(0, Date.now() - live.fetchedAt)
    }, { traceId });
    return {
      data: live.data,
      swCache: status === 'live' ? live.swCache : status,
      freshness: { status, fetchedAt: live.fetchedAt, source: live.source }
    };
  }

  const snapshot = loadLastGoodSnapshot(file, isValid);
  if (!snapshot) {
    debugLog.debug('feed.fallback_tier', { file, tier: 'empty', ageMs: null }, { traceId });
    return {
      data: null,
      swCache: 'offline',
      freshness: { status: 'offline', fetchedAt: null, source: null }
    };
  }
  debugLog.debug('feed.fallback_tier', {
    file,
    tier: 'snapshot',
    ageMs: Math.max(0, Date.now() - snapshot.fetchedAt)
  }, { traceId });
  return {
    data: snapshot.data,
    swCache: 'offline',
    freshness: { status: 'offline', fetchedAt: snapshot.fetchedAt || null, source: snapshot.source }
  };
}

/** Load one coalesced dashboard bundle and preserve per-feed freshness metadata. */
export async function loadDeskBundle(): Promise<DeskBundle> {
  // Coalesce overlapping refreshes (visibilitychange + timer + online) into one shared fetch.
  if (inFlightBundle) {
    debugLog.debug('feed.bundle_coalesced');
    return inFlightBundle;
  }
  const traceId = createTraceId();
  debugLog.time('feed.bundle', { traceId });
  inFlightBundle = (async () => {
    const settled = await Promise.allSettled([
      loadJsonWithSnapshot<DashboardPayload>(
        'data.json',
        isValidDashboard,
        traceId
      ),
      loadJsonWithSnapshot<MetaPayload>('meta.json', (v): v is MetaPayload => Boolean(v && typeof v === 'object' && !Array.isArray(v)), traceId),
      loadJsonWithSnapshot<HistorySnapshot[]>('history.json', (v): v is HistorySnapshot[] => Array.isArray(v), traceId),
      loadJsonWithSnapshot<AnalyticsPayload>('analytics.json', (v): v is AnalyticsPayload => Boolean(v && typeof v === 'object' && !Array.isArray(v)), traceId),
      loadJsonWithSnapshot<HealthPayload>('health.json', (v): v is HealthPayload => Boolean(v && typeof v === 'object' && !Array.isArray(v)), traceId),
      loadJsonWithSnapshot<TrackRecordEntry[]>('track_record.json', (v): v is TrackRecordEntry[] => Array.isArray(v), traceId)
    ]);

    const emptyFeed: CachedFeed<never> = {
      data: null,
      swCache: 'offline',
      freshness: { status: 'offline', fetchedAt: null, source: null }
    };
    const dataRes = settled[0].status === 'fulfilled' ? settled[0].value : emptyFeed;
    const metaRes = settled[1].status === 'fulfilled' ? settled[1].value : emptyFeed;
    const historyRes = settled[2].status === 'fulfilled' ? settled[2].value : emptyFeed;
    const analyticsRes = settled[3].status === 'fulfilled' ? settled[3].value : emptyFeed;
    const healthRes = settled[4].status === 'fulfilled' ? settled[4].value : emptyFeed;
    const trackRecordRes = settled[5].status === 'fulfilled' ? settled[5].value : emptyFeed;

    const data = dataRes.data;
    const swCache = dataRes.swCache;
    const schemaWarn = validateSchemaVersion(data);
    if (!data || !Array.isArray(data.ipos)) {
      debugLog.warn('feed.dashboard_unavailable', { traceId, schemaWarning: schemaWarn || 'unavailable' });
      throw new Error(schemaWarn || 'Data refreshing — unable to reach live feed right now.');
    }
    return {
      data,
      meta: metaRes.data,
      history: Array.isArray(historyRes.data) ? historyRes.data : [],
      analytics: analyticsRes.data,
      health: healthRes.data,
      trackRecord: Array.isArray(trackRecordRes.data) ? trackRecordRes.data : [],
      schemaWarn,
      swCache,
      freshness: dataRes.freshness,
      feedFreshness: {
        'data.json': dataRes.freshness,
        'meta.json': metaRes.freshness,
        'history.json': historyRes.freshness,
        'analytics.json': analyticsRes.freshness,
        'health.json': healthRes.freshness,
        'track_record.json': trackRecordRes.freshness
      }
    };
  })().finally(() => {
    inFlightBundle = null;
    debugLog.timeEnd('feed.bundle', { feedCount: 6 }, { traceId });
  });
  return inFlightBundle;
}

/** Parse a finite numeric metric from number or formatted string input. */
export function parseNum(v: unknown): number {
  if (typeof v === 'number') return Number.isFinite(v) ? v : 0;
  const m = String(v ?? '').replace(/,/g, '').match(/-?\d+(?:\.\d+)?/);
  return m ? parseFloat(m[0]) : 0;
}

/** Format an explicit IST update timestamp as a relative freshness label. */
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

/** Format an epoch timestamp as a relative age or an unavailable label. */
export function formatAgeMs(timestampMs: number | null, nowMs: number = Date.now()): string {
  if (timestampMs === null || !Number.isFinite(timestampMs) || timestampMs <= 0) return 'age unavailable';
  const mins = Math.max(0, Math.floor((nowMs - timestampMs) / 60000));
  return mins < 60 ? `${mins}m ago` : `${Math.floor(mins / 60)}h ${mins % 60}m ago`;
}

/** Render and download a square IPO decision card from the supplied snapshot values. */
export function downloadPngCard(name: string, board: string, verdict: string, score: string, accent: string, stats: Array<[string, string]>, updatedIst: string): void {
  // Why: Fixed square coordinates keep exported cards consistent across screen sizes.
  const traceId = debugLog.time('export.api_card');
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1080;
  const ctx = c.getContext('2d');
  if (!ctx) {
    debugLog.timeEnd('export.api_card', { outcome: 'canvas_unavailable' }, { traceId });
    debugLog.warn('export.api_card_canvas_unavailable', {}, { traceId });
    return;
  }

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
  debugLog.timeEnd('export.api_card', { outcome: 'downloaded' }, { traceId });
  debugLog.info('export.api_card_created', {}, { traceId });
}
