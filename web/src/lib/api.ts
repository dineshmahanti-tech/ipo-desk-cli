import type { AnalyticsPayload, DashboardPayload, DeskBundle, HistorySnapshot, MetaPayload, TrackRecordEntry } from './types';

const REMOTE_BASE = 'https://dineshmahanti-tech.github.io/ipo-desk-cli';
export const SUPPORTED_SCHEMA_MAJOR = '2';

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

async function fetchJsonWithMeta<T>(file: string): Promise<{ data: T | null; swCache: string }> {
  const stamp = Date.now();
  const candidates = [`./${file}?v=${stamp}`, `${REMOTE_BASE}/${file}?v=${stamp}`];
  for (const url of candidates) {
    try {
      const resp = await fetch(url, { cache: 'no-store' });
      if (resp.ok) {
        return { data: (await resp.json()) as T, swCache: resp.headers.get('X-SW-Cache') || '' };
      }
    } catch {
      // try next candidate
    }
  }
  return { data: null, swCache: 'offline' };
}

async function fetchJson<T>(file: string): Promise<T | null> {
  const res = await fetchJsonWithMeta<T>(file);
  return res.data;
}

export async function loadDeskBundle(): Promise<DeskBundle> {
  const [dataRes, meta, history, analytics, trackRecord] = await Promise.all([
    fetchJsonWithMeta<DashboardPayload>('data.json'),
    fetchJson<MetaPayload>('meta.json'),
    fetchJson<HistorySnapshot[]>('history.json'),
    fetchJson<AnalyticsPayload>('analytics.json'),
    fetchJson<TrackRecordEntry[]>('track_record.json')
  ]);

  const data = dataRes.data;
  const schemaWarn = validateSchemaVersion(data);
  if (!data || !Array.isArray(data.ipos)) {
    throw new Error(schemaWarn || 'Data refreshing — unable to reach live feed right now.');
  }
  return {
    data,
    meta,
    history: Array.isArray(history) ? history : [],
    analytics,
    trackRecord: Array.isArray(trackRecord) ? trackRecord : [],
    schemaWarn,
    swCache: dataRes.swCache
  };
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
  ctx.fillText('IPO DESK V5 · DECISION CARD', 96, 128);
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
