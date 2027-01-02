/** Render and share a report card using only the provided IPO snapshot. */
import type { IpoEntry } from '../lib/types';
import { APP_ORIGIN } from '../lib/config';
import { formatCurrencyMetric, formatMetric } from '../lib/ipoMetrics';
import { debugLog } from './debugLog';

/** Render a report-card PNG blob; return null when the browser cannot create a canvas or image. */
export async function generateReportCardBlob(ipo: IpoEntry): Promise<Blob | null> {
  const traceId = debugLog.time('export.report_card_render');
  // Why: Fixed square coordinates keep downloaded cards independent of the user's viewport size.
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1080;
  const ctx = c.getContext('2d');
  if (!ctx) {
    debugLog.timeEnd('export.report_card_render', { outcome: 'canvas_unavailable' }, { traceId });
    debugLog.warn('export.report_card_canvas_unavailable', {}, { traceId });
    return null;
  }

  // Pure OLED black backdrop
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, 1080, 1080);

  // Inner card border
  ctx.fillStyle = '#0b0b0b';
  ctx.strokeStyle = '#222222';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.roundRect(48, 48, 984, 984, 36);
  ctx.fill();
  ctx.stroke();

  // Brand header
  ctx.fillStyle = '#f1f5f9';
  ctx.font = '900 34px system-ui, -apple-system, sans-serif';
  ctx.fillText('We', 96, 126);
  ctx.fillStyle = '#f43f5e';
  ctx.fillText('♥', 154, 126);
  ctx.fillStyle = '#f1f5f9';
  ctx.fillText('IPO', 190, 126);

  ctx.fillStyle = '#94a3b8';
  ctx.font = '600 22px system-ui, sans-serif';
  ctx.fillText('Choose smarter. Invest better.', 96, 162);

  // Board & dates
  ctx.fillStyle = '#10b981';
  ctx.font = '800 22px system-ui, sans-serif';
  ctx.fillText(
    `${ipo.is_sme ? 'SME IPO' : 'MAINBOARD IPO'}  ·  ${ipo.price_band || 'Price TBD'}`,
    96,
    240
  );

  // Company name
  ctx.fillStyle = '#f8fafc';
  ctx.font = '900 56px system-ui, sans-serif';
  ctx.fillText(String(ipo.name || '').slice(0, 24), 96, 316);

  // Verdict badge
  const accent =
    ipo.badge_color === 'green' ? '#10b981' : ipo.badge_color === 'red' ? '#f43f5e' : '#f59e0b';
  ctx.fillStyle = accent;
  ctx.font = '900 34px system-ui, sans-serif';
  ctx.fillText(`${ipo.verdict}  ·  ${ipo.score_out_of_5 || ''}`, 96, 386);

  // Key badges grid
  const stats: Array<[string, string]> = [
    ['QIB SUB', formatMetric(ipo.sub_qib, 'x')],
    ['GMP %', ipo.gmp_text || formatMetric(ipo.gmp_pct, '%')],
    ['FRESH / OFS', `${formatMetric(ipo.fresh_pct, '%')} / ${formatMetric(ipo.ofs_pct, '%')}`],
    ['LOT COST', ipo.lot_cost || 'N/A'],
    ['TOTAL SUB', ipo.sub_total || 'Unavailable'],
    ['EV / PAN', formatCurrencyMetric(ipo.ev_per_pan)]
  ];
  stats.forEach(([lbl, val], idx) => {
    const x = 96 + (idx % 2) * 460;
    const y = 450 + Math.floor(idx / 2) * 140;
    ctx.fillStyle = '#121212';
    ctx.strokeStyle = '#222222';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(x, y, 428, 114, 18);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#94a3b8';
    ctx.font = '700 18px system-ui, sans-serif';
    ctx.fillText(lbl, x + 26, y + 40);
    ctx.fillStyle = '#f1f5f9';
    ctx.font = '800 32px ui-monospace, monospace';
    ctx.fillText(String(val).slice(0, 16), x + 26, y + 84);
  });

  // Takeaway
  ctx.fillStyle = '#cbd5e1';
  ctx.font = '600 22px system-ui, sans-serif';
  const note = String(ipo.summary_en || ipo.plain_reason || 'Check QIB demand, Fresh vs. OFS, and DRHP risks before bidding.').slice(0, 88);
  ctx.fillText(note, 96, 916);

  // Footer
  ctx.fillStyle = '#64748b';
  ctx.font = '700 20px system-ui, sans-serif';
  ctx.fillText(`${new URL(APP_ORIGIN).host}  ·  Educational only — not SEBI advice.`, 96, 982);

  const blob = await new Promise<Blob | null>((resolve) => c.toBlob((result) => resolve(result), 'image/png'));
  debugLog.timeEnd('export.report_card_render', { outcome: blob ? 'created' : 'blob_unavailable' }, { traceId });
  if (!blob) debugLog.warn('export.report_card_blob_unavailable', {}, { traceId });
  return blob;
}

/** Share the rendered report card when supported, otherwise download it locally. */
export async function shareOrDownloadReportCard(ipo: IpoEntry): Promise<'shared' | 'downloaded'> {
  const traceId = debugLog.time('export.report_card');
  const blob = await generateReportCardBlob(ipo);
  if (!blob) {
    debugLog.timeEnd('export.report_card', { outcome: 'render_failed' }, { traceId });
    return 'downloaded';
  }
  const slug = String(ipo.name || 'ipo').toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const fileName = `weloveipo-${slug}.png`;

  if (typeof navigator !== 'undefined' && navigator.share && navigator.canShare) {
    try {
      const file = new File([blob], fileName, { type: 'image/png' });
      if (navigator.canShare({ files: [file] })) {
        await navigator.share({
          files: [file],
          title: `${ipo.name} — WeLoveIPO Report Card`,
          text: `${ipo.name} (${ipo.verdict}) · Check live stats: ${APP_ORIGIN}`
        });
        debugLog.timeEnd('export.report_card', { outcome: 'shared' }, { traceId });
        debugLog.info('export.report_card_completed', { outcome: 'shared' }, { traceId });
        return 'shared';
      }
    } catch {
      // fall through to download
    }
  }

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fileName;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
  navigator.clipboard?.writeText(`${ipo.name} (${ipo.verdict}) — ${APP_ORIGIN}`).catch(() => {});
  debugLog.timeEnd('export.report_card', { outcome: 'downloaded' }, { traceId });
  debugLog.info('export.report_card_completed', { outcome: 'downloaded' }, { traceId });
  return 'downloaded';
}
