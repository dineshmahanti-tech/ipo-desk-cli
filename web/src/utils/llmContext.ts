/* Formats verified live IPO metrics into a clean plain-text prompt for external LLMs (Gemini/ChatGPT). */
import type { IpoEntry } from '../lib/types';
import { APP_ORIGIN } from '../lib/config';
import { formatCurrencyMetric, formatMetric } from '../lib/ipoMetrics';
import { buildXray } from './drhpBouncer';
import { analyzeIpoBrain, type BrainAnalysisOptions } from '../intelligence/ipoBrain';

export function buildLlmContext(ipo: IpoEntry, context: BrainAnalysisOptions = {}): string {
  const xray = buildXray(ipo);
  const brain = analyzeIpoBrain(ipo, { ...context, reasoningEffort: 'deep' });
  const anomalies = brain.anomalies.length > 0
    ? brain.anomalies.map((a) => `- [${a.tone.toUpperCase()}] ${a.label}: ${a.detail}`).join('\n')
    : '- None flagged in current snapshot.';
  const lines = [
    `Analyze this Indian ${ipo.is_sme ? 'SME' : 'Mainboard'} IPO objectively (educational research, not SEBI advice):`,
    ``,
    `Company: ${ipo.name}`,
    `Stage: ${ipo.lifecycle_stage || 'unknown'} | Verdict: ${ipo.verdict} (${ipo.score_out_of_5 || 'N/A'})`,
    `Own Brain Score: ${brain.fieldsUsed.length > 0 ? `${brain.score}/100` : 'Unavailable'} (${brain.confidencePct}% evidence confidence — ${brain.stance}; uncertainty ${brain.uncertaintyBand.low}–${brain.uncertaintyBand.high}/100)`,
    `Close Date: ${ipo.close_date || 'TBD'} | Allotment: ${ipo.allotment_date || 'TBD'} | Listing: ${ipo.listing_date || 'TBD'}`,
    `Price / Lot: ${ipo.price_band || 'N/A'} | Lot Cost: ${ipo.lot_cost || 'N/A'}`,
    `GMP (unofficial): ${ipo.gmp_text || 'Unavailable'} (${formatMetric(ipo.gmp_pct, '%')})`,
    `Subscription: Total ${ipo.sub_total || 'Unavailable'} | QIB ${formatMetric(ipo.sub_qib, 'x')} | NII ${formatMetric(ipo.sub_nii, 'x')} | Retail ${formatMetric(ipo.sub_retail, 'x')}`,
    `Expected Value / PAN: ${formatCurrencyMetric(ipo.ev_per_pan)}`,
    `Feed evidence: used ${brain.fieldsUsed.join(', ') || 'Unavailable'} | missing ${brain.fieldsMissing.join(', ') || 'none reported'} | timestamp ${context.snapshotUpdatedIst || 'Unavailable'} | freshness ${brain.freshness}`,
    ``,
    `WeLoveIPO 30s X-Ray:`,
    `- Buyer Signal: ${xray.buyerBadge}`,
    `- The Good: ${xray.good}`,
    `- The Catch: ${xray.catchLine}`,
    ``,
    `Detected Anomalies:`,
    anomalies,
    ``,
    `Please explain:`,
    `1. Are QIB demand and GMP aligned, or is this hype risk?`,
    `2. Key DRHP / valuation checks to inspect before applying.`,
    `3. Difference between Listing-Day exit vs. Long-Term hold here.`,
    ``,
    `Source: ${APP_ORIGIN}`
  ];
  return lines.join('\n');
}

export async function copyLlmContext(ipo: IpoEntry, context: BrainAnalysisOptions = {}): Promise<boolean> {
  const text = buildLlmContext(ipo, context);
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fallback below for non-HTTPS or restricted contexts.
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch {
    return false;
  }
}
