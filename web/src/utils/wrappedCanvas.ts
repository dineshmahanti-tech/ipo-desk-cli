/** Render a local diary summary card and use the platform share sheet when it supports files. */
import type { DiaryEntry } from './ipoDiaryStore';
import { summarizeDiary } from './ipoDiaryStore';
import { APP_ORIGIN } from '../lib/config';
import { debugLog } from './debugLog';

function getPersona(hitRatePct: number, netPnl: number, applied: number): string {
  if (applied === 0) return 'The Disciplined Observer';
  if (netPnl > 15000 && hitRatePct >= 40) return 'The Sniper';
  if (netPnl > 0) return 'The Patient Holder';
  if (hitRatePct < 20 && applied >= 5) return 'The Lottery Optimist';
  return 'The QIB Shadow';
}

/** Create a diary image without transmitting entries; fall back to a local download. */
export async function shareOrDownloadWrapped(entries: DiaryEntry[]): Promise<'shared' | 'downloaded'> {
  const traceId = debugLog.time('export.wrapped');
  const s = summarizeDiary(entries);
  const totalBlocked = entries.reduce((acc, e) => acc + Number(e.amountBlocked || 0), 0);
  const sortedByPnl = [...entries].sort((a, b) => (b.realizedPnl || 0) - (a.realizedPnl || 0));
  const best = sortedByPnl[0];
  const worst = sortedByPnl[sortedByPnl.length - 1];
  const persona = getPersona(s.hitRatePct, s.netPnl, s.applied);

  // Why: Fixed square coordinates keep downloaded cards independent of the user's viewport size.
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1080;
  const ctx = c.getContext('2d');
  if (!ctx) {
    debugLog.timeEnd('export.wrapped', { outcome: 'canvas_unavailable' }, { traceId });
    debugLog.warn('export.wrapped_canvas_unavailable', {}, { traceId });
    return 'downloaded';
  }

  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, 1080, 1080);

  ctx.fillStyle = '#0b0b0b';
  ctx.strokeStyle = '#222222';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.roundRect(48, 48, 984, 984, 36);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#10b981';
  ctx.font = '800 26px system-ui, sans-serif';
  ctx.fillText('IPO WRAPPED  ·  MY DIARY', 96, 128);

  ctx.fillStyle = '#f8fafc';
  ctx.font = '900 58px system-ui, sans-serif';
  ctx.fillText(persona, 96, 218);

  ctx.fillStyle = '#94a3b8';
  ctx.font = '600 22px system-ui, sans-serif';
  ctx.fillText('100% private local summary · We ♥ IPO', 96, 260);

  const boxes: Array<[string, string, string]> = [
    ['CASH BLOCKED', `₹${totalBlocked.toLocaleString('en-IN')}`, '#f59e0b'],
    ['ALLOTMENT HIT RATE', `${s.hitRatePct}% (${s.allotted}/${s.applied})`, '#38bdf8'],
    ['NET REALIZED P&L', `${s.netPnl >= 0 ? '+' : ''}₹${s.netPnl.toLocaleString('en-IN')}`, s.netPnl >= 0 ? '#10b981' : '#f43f5e'],
    ['BEST OUTCOME', best ? `${best.name.slice(0, 14)} (${best.realizedPnl >= 0 ? '+' : ''}₹${best.realizedPnl})` : '—', '#10b981']
  ];

  boxes.forEach(([lbl, val, col], idx) => {
    const x = 96 + (idx % 2) * 460;
    const y = 330 + Math.floor(idx / 2) * 200;
    ctx.fillStyle = '#121212';
    ctx.strokeStyle = '#222222';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(x, y, 428, 160, 22);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#94a3b8';
    ctx.font = '700 18px system-ui, sans-serif';
    ctx.fillText(lbl, x + 28, y + 52);
    ctx.fillStyle = col;
    ctx.font = '900 32px ui-monospace, monospace';
    ctx.fillText(String(val).slice(0, 20), x + 28, y + 114);
  });

  if (worst && entries.length > 1) {
    ctx.fillStyle = '#94a3b8';
    ctx.font = '600 22px system-ui, sans-serif';
    ctx.fillText(`Toughest lesson: ${worst.name.slice(0, 22)} (${worst.realizedPnl >= 0 ? '+' : ''}₹${worst.realizedPnl})`, 96, 820);
  }

  ctx.fillStyle = '#10b981';
  ctx.font = '800 26px system-ui, sans-serif';
  ctx.fillText('We', 96, 946);
  ctx.fillStyle = '#f43f5e';
  ctx.fillText('♥', 142, 946);
  ctx.fillStyle = '#f1f5f9';
  ctx.fillText(`IPO  ·  ${new URL(APP_ORIGIN).host}`, 172, 946);

  ctx.fillStyle = '#64748b';
  ctx.font = '600 19px system-ui, sans-serif';
  ctx.fillText('Choose smarter. Invest better.  ·  Not SEBI investment advice.', 96, 984);

  const blob: Blob | null = await new Promise((resolve) => c.toBlob((b) => resolve(b), 'image/png'));
  if (!blob) {
    debugLog.timeEnd('export.wrapped', { outcome: 'blob_unavailable' }, { traceId });
    debugLog.warn('export.wrapped_blob_unavailable', {}, { traceId });
    return 'downloaded';
  }

  if (typeof navigator !== 'undefined' && navigator.share && navigator.canShare) {
    try {
      const file = new File([blob], 'weloveipo-wrapped.png', { type: 'image/png' });
      if (navigator.canShare({ files: [file] })) {
        await navigator.share({
          files: [file],
          title: 'My IPO Wrapped — WeLoveIPO',
          text: `My IPO Wrapped persona: ${persona} (${s.hitRatePct}% hit rate). Track yours: ${APP_ORIGIN}/tools`
        });
        debugLog.timeEnd('export.wrapped', { outcome: 'shared' }, { traceId });
        debugLog.info('export.wrapped_completed', { outcome: 'shared' }, { traceId });
        return 'shared';
      }
    } catch {
      // fall through to download
    }
  }

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'weloveipo-wrapped.png';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
  debugLog.timeEnd('export.wrapped', { outcome: 'downloaded' }, { traceId });
  debugLog.info('export.wrapped_completed', { outcome: 'downloaded' }, { traceId });
  return 'downloaded';
}
