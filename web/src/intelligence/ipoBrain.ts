/* Deterministic zero-API analytical brain for WeLoveIPO.
 * Synthesizes QIB, NII, Retail, GMP%, Fresh vs OFS, and EV/PAN into transparent
 * signals with explicit confidence levels and plain-English reasoning factors.
 */
import type { IpoEntry } from '../lib/types';
import { finiteMetric } from '../lib/ipoMetrics';
import ipoHeuristics from '../lib/ipoPolicy';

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

function parseFreshOfs(ipo: IpoEntry): { freshPct: number | null; ofsPct: number | null } {
  const rawFresh = finiteMetric(ipo.fresh_pct);
  const rawOfs = finiteMetric(ipo.ofs_pct);
  if (rawFresh !== null || rawOfs !== null) {
    return {
      freshPct: rawFresh === null ? null : Math.min(100, Math.max(0, rawFresh)),
      ofsPct: rawOfs === null ? null : Math.min(100, Math.max(0, rawOfs))
    };
  }
  const text = `${String(ipo.issue_size || '')} ${String(ipo.fresh_issue || '')} ${String(ipo.ofs || '')}`.toLowerCase();
  const ofsMatch = text.match(/ofs[^0-9]{0,8}(\d{1,3})\s*%/);
  const freshMatch = text.match(/fresh[^0-9]{0,8}(\d{1,3})\s*%/);
  const ofsPct = ofsMatch ? Number(ofsMatch[1]) : null;
  const freshPct = freshMatch ? Number(freshMatch[1]) : ofsPct !== null ? Math.max(0, 100 - ofsPct) : null;
  return { freshPct, ofsPct };
}

export function analyzeIpoBrain(ipo: IpoEntry): BrainAssessment {
  const qib = finiteMetric(ipo.sub_qib);
  const nii = finiteMetric(ipo.sub_nii);
  const retail = finiteMetric(ipo.sub_retail);
  const gmpPct = finiteMetric(ipo.gmp_pct);
  const ev = finiteMetric(ipo.ev_per_pan);
  const { freshPct, ofsPct } = parseFreshOfs(ipo);
  const pe = finiteMetric(ipo.pe_ratio ?? ipo.pe);
  const policy = ipoHeuristics.brain;

  let score = 50;
  let dataPoints = 0;
  const factors: string[] = [];
  const anomalies: BrainAnomaly[] = [];

  if (qib !== null) {
    dataPoints++;
    if (qib >= policy.qib_strong_x) {
      score += 18;
      factors.push(`Strong QIB demand (${qib.toFixed(1)}x) signals institutional conviction.`);
    } else if (qib >= policy.qib_healthy_x) {
      score += 10;
      factors.push(`Healthy QIB backing (${qib.toFixed(1)}x) supports demand quality.`);
    } else if (qib < policy.qib_weak_x) {
      score -= 14;
      factors.push(`Soft QIB participation (${qib.toFixed(1)}x) — big funds are waiting.`);
    }
  }

  if (gmpPct !== null) {
    dataPoints++;
    if (gmpPct >= policy.gmp_aligned_pct && qib !== null && qib >= policy.qib_healthy_x) {
      score += 12;
      factors.push(`GMP (${gmpPct.toFixed(0)}%) aligns with strong QIB demand.`);
    } else if (gmpPct >= policy.gmp_aligned_pct && qib !== null && qib < policy.qib_moderate_x) {
      score -= 10;
      factors.push(`Elevated GMP (${gmpPct.toFixed(0)}%) lacks institutional backing.`);
    } else if (gmpPct < 0) {
      score -= 12;
      factors.push(`Negative GMP (${gmpPct.toFixed(0)}%) signals weak listing mood.`);
    }
  }

  if (retail !== null) {
    dataPoints++;
    if (retail >= policy.retail_crowded_x && qib !== null && qib < policy.qib_moderate_x) {
      score -= 8;
      anomalies.push({
        id: 'smart_crowd_divergence',
        label: 'Smart Money vs. Crowd Divergence',
        tone: 'red',
        detail: `Retail (${retail.toFixed(1)}x) is crowded while QIB (${qib.toFixed(1)}x) stays light.`
      });
    } else if (nii !== null && qib !== null && nii >= policy.nii_strong_x && qib >= policy.qib_backing_x) {
      score += 6;
    }
  }

  if (ofsPct !== null) {
    dataPoints++;
    if (ofsPct >= policy.ofs_majority_pct) {
      score -= 12;
      factors.push(`High OFS (${ofsPct}%) — proceeds largely exit existing holders.`);
      anomalies.push({
        id: 'ofs_exit_risk',
        label: 'High OFS Exit Share',
        tone: 'amber',
        detail: `${ofsPct}% Offer for Sale means limited fresh growth capital entering the company.`
      });
    } else if (freshPct !== null && freshPct >= policy.fresh_majority_pct) {
      score += 8;
      factors.push(`Fresh Issue (${freshPct}%) funds business growth or debt reduction.`);
    }
  }

  if (pe !== null && pe > 0) {
    dataPoints++;
    if (pe > policy.pe_expensive_x) {
      score -= 10;
      factors.push(`Steep valuation (P/E ${pe.toFixed(0)}x) leaves narrow margin of safety.`);
      anomalies.push({
        id: 'valuation_stretch',
        label: 'Valuation Stretch',
        tone: 'amber',
        detail: `P/E ${pe.toFixed(0)}x prices in aggressive future growth.`
      });
    } else if (pe <= policy.pe_fair_x) {
      score += 6;
      factors.push(`Reasonable valuation multiple (P/E ${pe.toFixed(0)}x).`);
    }
  }

  if (ev !== null && ev > 0) {
    dataPoints++;
    score += 4;
  }

  if (gmpPct !== null && qib !== null && gmpPct >= policy.hype_gmp_pct && qib < policy.qib_moderate_x) {
    anomalies.push({
      id: 'hype_trap',
      label: 'Hype vs. QIB Gap',
      tone: 'red',
      detail: `GMP (${gmpPct.toFixed(0)}%) runs ahead of QIB (${qib.toFixed(1)}x). Wait for Day-3 2 PM IST.`
    });
  } else if (qib !== null && gmpPct !== null && qib >= policy.qib_backing_x && gmpPct >= policy.gmp_backing_pct) {
    anomalies.push({
      id: 'institutional_aligned',
      label: 'Institutional Aligned',
      tone: 'green',
      detail: `Both QIB (${qib.toFixed(1)}x) and GMP (${gmpPct.toFixed(0)}%) reinforce conviction.`
    });
  }

  if (dataPoints === 0) {
    return {
      score: 0,
      confidence: 'Low',
      stance: 'Selective / Watch',
      tone: 'amber',
      anomalies: [],
      factors: ['Live metric data unavailable — refresh the feed before reviewing this assessment.']
    };
  }

  score = Math.max(5, Math.min(98, Math.round(score)));
  const confidence: BrainAssessment['confidence'] =
    dataPoints >= policy.confidence_high_points ? 'High' : dataPoints >= policy.confidence_medium_points ? 'Medium' : 'Low';
  const stance: BrainAssessment['stance'] =
    score >= policy.stance_strong_score ? 'Strong Setup' : score >= policy.stance_watch_score ? 'Selective / Watch' : 'High Caution';
  const tone: BrainAssessment['tone'] =
    score >= policy.stance_strong_score ? 'green' : score >= policy.stance_watch_score ? 'amber' : 'red';

  if (factors.length === 0) {
    factors.push('Limited live metrics so far — monitor Day-2/Day-3 QIB updates.');
  }

  return { score, confidence, stance, tone, anomalies: anomalies.slice(0, 2), factors: factors.slice(0, 3) };
}
