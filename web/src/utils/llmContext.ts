/* Formats verified live IPO metrics into a clean plain-text prompt for external LLMs (Gemini/ChatGPT). */
import type { IpoEntry } from '../lib/types';
import { buildXray } from './drhpBouncer';
import { analyzeIpoBrain } from '../intelligence/ipoBrain';

export function buildLlmContext(ipo: IpoEntry): string {
  const xray = buildXray(ipo);
  const brain = analyzeIpoBrain(ipo);
  const anomalies = brain.anomalies.length > 0
    ? brain.anomalies.map((a) => `- [${a.tone.toUpperCase()}] ${a.label}: ${a.detail}`).join('\n')
    : '- None flagged in current snapshot.';
  const lines = [
    `Analyze this Indian ${ipo.is_sme ? 'SME' : 'Mainboard'} IPO objectively (educational research, not SEBI advice):`,
    ``,
    `Company: ${ipo.name}`,
    `Stage: ${ipo.lifecycle_stage || 'unknown'} | Verdict: ${ipo.verdict} (${ipo.score_out_of_5 || 'N/A'})`,
    `Own Brain Score: ${brain.score}/100 (${brain.confidence} confidence — ${brain.stance})`,
    `Close Date: ${ipo.close_date || 'TBD'} | Allotment: ${ipo.allotment_date || 'TBD'} | Listing: ${ipo.listing_date || 'TBD'}`,
    `Price / Lot: ${ipo.price_band || 'N/A'} | Lot Cost: ${ipo.lot_cost || 'N/A'}`,
    `GMP (unofficial): ${ipo.gmp_text || 'N/A'} (${ipo.gmp_pct ?? 0}%)`,
    `Subscription: Total ${ipo.sub_total || '0x'} | QIB ${ipo.sub_qib ?? 0}x | NII ${ipo.sub_nii ?? 0}x | Retail ${ipo.sub_retail ?? 0}x`,
    `Expected Value / PAN: ₹${Number(ipo.ev_per_pan || 0).toLocaleString('en-IN')}`,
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
    `Source: https://weloveipo.pages.dev`
  ];
  return lines.join('\n');
}

export async function copyLlmContext(ipo: IpoEntry): Promise<boolean> {
  const text = buildLlmContext(ipo);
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
