/* Deterministic zero-API analytical brain for WeLoveIPO.
 * Synthesizes QIB, NII, Retail, GMP%, Fresh vs OFS, and EV/PAN into transparent
 * signals with explicit confidence levels and plain-English reasoning factors.
 */
import type { IpoEntry } from '../lib/types';

export interface BrainAnomaly {
  id: 'smart_crowd_divergence' | 'ofs_exit_risk' | 'hype_trap' | 'valuation_stretch' | 'institutional_aligned';
  label: string;
  tone: 'green' | 'amber' | 'red';
  detail: string;
}

export interface BrainAssessment {
  score: number; // 0-100 deterministic score
  confidence: 'High' | 'Medium' | 'Low';
  stance: 'Strong Setup' | 'Selective / Watch' | 'High Caution';
  tone: 'green' | 'amber' | 'red';
  anomalies: BrainAnomaly[];
  factors: string[];
}

function num(v: unknown): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function parseFreshOfs(ipo: IpoEntry): { freshPct: number | null; ofsPct: number | null } {
  const rawFresh = num((ipo as Record<string, unknown>).fresh_pct);
  const rawOfs = num((ipo as Record<string, unknown>).ofs_pct);
  if (rawFresh > 0 || rawOfs > 0) {
    return { freshPct: Math.min(100, Math.max(0, rawFresh)), ofsPct: Math.min(100, Math.max(0, rawOfs)) };
  }
  const text = `${String(ipo.issue_size || '')} ${String((ipo as Record<string, unknown>).fresh_issue || '')} ${String((ipo as Record<string, unknown>).ofs || '')}`.toLowerCase();
  const ofsMatch = text.match(/ofs[^0-9]{0,8}(\d{1,3})\s*%/);
  const freshMatch = text.match(/fresh[^0-9]{0,8}(\d{1,3})\s*%/);
  const ofsPct = ofsMatch ? Number(ofsMatch[1]) : null;
  const freshPct = freshMatch ? Number(freshMatch[1]) : ofsPct !== null ? Math.max(0, 100 - ofsPct) : null;
  return { freshPct, ofsPct };
}

export function analyzeIpoBrain(ipo: IpoEntry): BrainAssessment {
  const qib = Math.max(0, num(ipo.sub_qib));
  const nii = Math.max(0, num(ipo.sub_nii));
  const retail = Math.max(0, num(ipo.sub_retail));
  const gmpPct = num(ipo.gmp_pct);
  const ev = num(ipo.ev_per_pan);
  const { freshPct, ofsPct } = parseFreshOfs(ipo);
  const pe = num((ipo as Record<string, unknown>).pe_ratio ?? (ipo as Record<string, unknown>).pe);

  let score = 50;
  let dataPoints = 0;
  const factors: string[] = [];
  const anomalies: BrainAnomaly[] = [];

  if (qib > 0) {
    dataPoints++;
    if (qib >= 25) {
      score += 18;
      factors.push(`Strong QIB demand (${qib.toFixed(1)}x) signals institutional conviction.`);
    } else if (qib >= 5) {
      score += 10;
      factors.push(`Healthy QIB backing (${qib.toFixed(1)}x) supports demand quality.`);
    } else if (qib < 1) {
      score -= 14;
      factors.push(`Soft QIB participation (${qib.toFixed(1)}x) — big funds are waiting.`);
    }
  }

  if (gmpPct !== 0) {
    dataPoints++;
    if (gmpPct >= 20 && qib >= 5) {
      score += 12;
      factors.push(`GMP (${gmpPct.toFixed(0)}%) aligns with strong QIB demand.`);
    } else if (gmpPct >= 20 && qib < 2) {
      score -= 10;
      factors.push(`Elevated GMP (${gmpPct.toFixed(0)}%) lacks institutional backing.`);
    } else if (gmpPct < 0) {
      score -= 12;
      factors.push(`Negative GMP (${gmpPct.toFixed(0)}%) signals weak listing mood.`);
    }
  }

  if (retail > 0) {
    dataPoints++;
    if (retail >= 50 && qib < 2) {
      score -= 8;
      anomalies.push({
        id: 'smart_crowd_divergence',
        label: 'Smart Money vs. Crowd Divergence',
        tone: 'red',
        detail: `Retail (${retail.toFixed(1)}x) is crowded while QIB (${qib.toFixed(1)}x) stays light.`
      });
    } else if (nii >= 10 && qib >= 10) {
      score += 6;
    }
  }

  if (ofsPct !== null) {
    dataPoints++;
    if (ofsPct >= 75) {
      score -= 12;
      factors.push(`High OFS (${ofsPct}%) — proceeds largely exit existing holders.`);
      anomalies.push({
        id: 'ofs_exit_risk',
        label: 'High OFS Exit Share',
        tone: 'amber',
        detail: `${ofsPct}% Offer for Sale means limited fresh growth capital entering the company.`
      });
    } else if (freshPct !== null && freshPct >= 60) {
      score += 8;
      factors.push(`Fresh Issue (${freshPct}%) funds business growth or debt reduction.`);
    }
  }

  if (pe > 0) {
    dataPoints++;
    if (pe > 75) {
      score -= 10;
      factors.push(`Steep valuation (P/E ${pe.toFixed(0)}x) leaves narrow margin of safety.`);
      anomalies.push({
        id: 'valuation_stretch',
        label: 'Valuation Stretch',
        tone: 'amber',
        detail: `P/E ${pe.toFixed(0)}x prices in aggressive future growth.`
      });
    } else if (pe <= 28) {
      score += 6;
      factors.push(`Reasonable valuation multiple (P/E ${pe.toFixed(0)}x).`);
    }
  }

  if (ev > 0) {
    dataPoints++;
    score += 4;
  }

  if (gmpPct >= 15 && qib < 2) {
    anomalies.push({
      id: 'hype_trap',
      label: 'Hype vs. QIB Gap',
      tone: 'red',
      detail: `GMP (${gmpPct.toFixed(0)}%) runs ahead of QIB (${qib.toFixed(1)}x). Wait for Day-3 2 PM IST.`
    });
  } else if (qib >= 10 && gmpPct >= 5) {
    anomalies.push({
      id: 'institutional_aligned',
      label: 'Institutional Aligned',
      tone: 'green',
      detail: `Both QIB (${qib.toFixed(1)}x) and GMP (${gmpPct.toFixed(0)}%) reinforce conviction.`
    });
  }

  score = Math.max(5, Math.min(98, Math.round(score)));
  const confidence: BrainAssessment['confidence'] = dataPoints >= 4 ? 'High' : dataPoints >= 2 ? 'Medium' : 'Low';
  const stance: BrainAssessment['stance'] =
    score >= 68 ? 'Strong Setup' : score >= 45 ? 'Selective / Watch' : 'High Caution';
  const tone: BrainAssessment['tone'] = score >= 68 ? 'green' : score >= 45 ? 'amber' : 'red';

  if (factors.length === 0) {
    factors.push('Limited live metrics so far — monitor Day-2/Day-3 QIB updates.');
  }

  return { score, confidence, stance, tone, anomalies: anomalies.slice(0, 2), factors: factors.slice(0, 3) };
}
