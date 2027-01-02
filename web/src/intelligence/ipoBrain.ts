/** Deterministic IPO analysis with explicit evidence coverage, freshness, uncertainty, and trace steps. */
import type { IpoEntry } from '../lib/types';
import { formatAgeIst } from '../lib/api';
import { finiteMetric } from '../lib/ipoMetrics';
import ipoHeuristics from '../lib/ipoPolicy';
import { getAnchorLockinBadge } from '../utils/drhpBouncer';

export type ReasoningEffort = 'fast' | 'balanced' | 'deep';
export type BrainFreshness = 'fresh' | 'warn' | 'stale';

export interface BrainAnomaly {
  id: 'smart_crowd_divergence' | 'ofs_exit_risk' | 'hype_trap' | 'valuation_stretch' | 'institutional_aligned';
  label: string;
  tone: 'green' | 'amber' | 'red';
  detail: string;
}

export interface ThinkingTraceStep {
  stage: 'quick-check' | 'scorecard' | 'draft' | 'counter-case' | 'evidence-check' | 'verdict';
  title: string;
  detail: string;
  fields: string[];
}

export interface BrainAnalysisOptions {
  reasoningEffort?: ReasoningEffort;
  snapshotUpdatedIst?: string;
  snapshotStatus?: 'live' | 'cached' | 'offline' | string;
  nowMs?: number;
}

export interface BrainAssessment {
  score: number;
  confidence: 'High' | 'Medium' | 'Low';
  confidencePct: number;
  uncertaintyBand: { low: number; high: number };
  stance: 'Strong Setup' | 'Selective / Watch' | 'High Caution';
  tone: 'green' | 'amber' | 'red';
  reasoningEffort: ReasoningEffort;
  freshness: BrainFreshness;
  strongVerdictBlocked: boolean;
  anomalies: BrainAnomaly[];
  factors: string[];
  fieldsUsed: string[];
  fieldsMissing: string[];
  trace: ThinkingTraceStep[];
}

function parseFreshOfs(ipo: IpoEntry): {
  freshPct: number | null;
  ofsPct: number | null;
  freshField: string;
  ofsField: string;
} {
  const rawFresh = finiteMetric(ipo.fresh_pct);
  const rawOfs = finiteMetric(ipo.ofs_pct);
  if (rawFresh !== null || rawOfs !== null) {
    return {
      freshPct: rawFresh === null ? null : Math.min(100, Math.max(0, rawFresh)),
      ofsPct: rawOfs === null ? null : Math.min(100, Math.max(0, rawOfs)),
      freshField: 'fresh_pct',
      ofsField: 'ofs_pct'
    };
  }
  const text = `${String(ipo.issue_size || '')} ${String(ipo.fresh_issue || '')} ${String(ipo.ofs || '')}`.toLowerCase();
  // Why: source text is a fallback only when numeric issue-mix fields are absent.
  const ofsMatch = text.match(/ofs[^0-9]{0,8}(\d{1,3})\s*%/);
  const freshMatch = text.match(/fresh[^0-9]{0,8}(\d{1,3})\s*%/);
  const ofsPct = ofsMatch ? Number(ofsMatch[1]) : null;
  const freshPct = freshMatch ? Number(freshMatch[1]) : null;
  return {
    freshPct,
    ofsPct,
    freshField: freshMatch ? 'fresh_issue' : 'fresh_pct',
    ofsField: ofsMatch ? 'ofs' : 'ofs_pct'
  };
}

function getFreshness(options: BrainAnalysisOptions): BrainFreshness {
  const age = formatAgeIst(options.snapshotUpdatedIst, options.nowMs);
  if (age.level === 'stale' || options.snapshotStatus === 'offline' || options.snapshotStatus === 'failed') return 'stale';
  if (age.level === 'warn' || options.snapshotStatus === 'cached' || options.snapshotStatus === 'partial') return 'warn';
  return 'fresh';
}

/** Score the supplied IPO using the selected reasoning tier without filling missing evidence. */
export function analyzeIpoBrain(ipo: IpoEntry, options: BrainAnalysisOptions = {}): BrainAssessment {
  const reasoningEffort = options.reasoningEffort || 'balanced';
  const qib = finiteMetric(ipo.sub_qib);
  const nii = finiteMetric(ipo.sub_nii);
  const retail = finiteMetric(ipo.sub_retail);
  const gmpPct = finiteMetric(ipo.gmp_pct);
  const ev = finiteMetric(ipo.ev_per_pan);
  const { freshPct, ofsPct, freshField, ofsField } = parseFreshOfs(ipo);
  const pe = finiteMetric(ipo.pe_ratio ?? ipo.pe);
  const policy = ipoHeuristics.brain;
  const freshness = getFreshness(options);

  let score = 50;
  const factors: string[] = [];
  const anomalies: BrainAnomaly[] = [];
  const fieldsUsed: string[] = [];
  const fieldsMissing: string[] = [];
  const trace: ThinkingTraceStep[] = [];
  const mark = (field: string, present: boolean) => (present ? fieldsUsed : fieldsMissing).push(field);
  mark('sub_qib', qib !== null);
  mark('sub_nii', nii !== null);
  mark('sub_retail', retail !== null);
  mark('gmp_pct', gmpPct !== null);
  mark(freshField, freshPct !== null);
  mark(ofsField, ofsPct !== null);
  mark('pe_ratio', pe !== null);
  mark('sub_qib_ex_anchor', false);
  mark('peer_pe_ratio', false);
  mark('listing_date', Boolean(ipo.listing_date));
  mark('ev_per_pan', ev !== null);

  if (qib !== null) {
    if (qib >= policy.qib_strong_x) {
      score += 18;
      factors.push(`Strong public QIB demand (${qib.toFixed(1)}x) signals institutional conviction.`);
    } else if (qib >= policy.qib_healthy_x) {
      score += 10;
      factors.push(`Healthy public QIB backing (${qib.toFixed(1)}x) supports demand quality.`);
    } else if (qib < policy.qib_weak_x) {
      score -= 14;
      factors.push(`Soft QIB participation (${qib.toFixed(1)}x) — institutional demand is light.`);
    }
  }

  if (reasoningEffort === 'fast') {
    if (gmpPct !== null && qib !== null && gmpPct >= policy.hype_gmp_pct && qib < policy.qib_moderate_x) {
      score -= 10;
      factors.push(`Hype check: GMP (${gmpPct.toFixed(0)}%) is not backed by QIB (${qib.toFixed(1)}x).`);
      anomalies.push({
        id: 'hype_trap',
        label: 'Hype vs. QIB Gap',
        tone: 'red',
        detail: 'Fast check found elevated unofficial GMP without comparable public QIB demand.'
      });
    } else if (gmpPct !== null && gmpPct < 0) {
      score -= 8;
      factors.push(`Negative GMP (${gmpPct.toFixed(0)}%) is a caution flag; GMP remains unofficial.`);
    }
    if (ofsPct !== null && ofsPct >= policy.ofs_majority_pct) {
      score -= 8;
      factors.push(`High OFS (${ofsPct}%) limits the fresh-capital share.`);
    } else if (freshPct !== null && freshPct >= policy.fresh_majority_pct) {
      score += 4;
      factors.push(`Fresh Issue (${freshPct}%) is the majority of the reported issue mix.`);
    }
  } else {
    if (nii !== null && retail !== null && qib !== null) {
      if ((nii >= policy.nii_strong_x || retail >= policy.retail_crowded_x) && qib < policy.qib_moderate_x) {
        score -= 8;
        anomalies.push({
          id: 'smart_crowd_divergence',
          label: 'Crowd / Institutional Divergence',
          tone: 'red',
          detail: `NII (${nii.toFixed(1)}x) / Retail (${retail.toFixed(1)}x) demand is ahead of QIB (${qib.toFixed(1)}x).`
        });
      } else if (nii >= policy.nii_strong_x && qib >= policy.qib_backing_x) {
        score += 4;
        factors.push(`NII (${nii.toFixed(1)}x) and QIB (${qib.toFixed(1)}x) participation are aligned.`);
      }
    }

    if (gmpPct !== null) {
      if (gmpPct >= policy.gmp_aligned_pct && qib !== null && qib >= policy.qib_healthy_x) {
        score += 12;
        factors.push(`Unofficial GMP (${gmpPct.toFixed(0)}%) aligns with QIB demand.`);
      } else if (gmpPct >= policy.gmp_aligned_pct && qib !== null && qib < policy.qib_moderate_x) {
        score -= 10;
        factors.push(`Elevated GMP (${gmpPct.toFixed(0)}%) lacks institutional backing.`);
      } else if (gmpPct < 0) {
        score -= 12;
        factors.push(`Negative GMP (${gmpPct.toFixed(0)}%) signals weak listing mood.`);
      }
    }

    if (ofsPct !== null && ofsPct >= policy.ofs_majority_pct) {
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

    if (pe !== null && pe > 0) {
      if (pe > policy.pe_expensive_x) {
        score -= 10;
        factors.push(`Steep valuation (P/E ${pe.toFixed(0)}x) leaves a narrow margin of safety.`);
        anomalies.push({
          id: 'valuation_stretch',
          label: 'Valuation Stretch',
          tone: 'amber',
          detail: `P/E ${pe.toFixed(0)}x; peer P/E is unavailable for a relative comparison.`
        });
      } else if (pe <= policy.pe_fair_x) {
        score += 6;
        factors.push(`Reported P/E (${pe.toFixed(0)}x) is within the configured reference range; peer data is unavailable.`);
      }
    }
    if (ev !== null && ev > 0) score += 4;

    const anchorLockin = ipo.listing_date ? getAnchorLockinBadge(ipo.listing_date, new Date(options.nowMs ?? Date.now())) : null;
    if (anchorLockin) factors.push(`Anchor lock-in context: ${anchorLockin.label}.`);
    else if (!ipo.listing_date) fieldsMissing.push('listing_date (anchor lock-in)');

    if (gmpPct !== null && qib !== null && gmpPct >= policy.hype_gmp_pct && qib < policy.qib_moderate_x) {
      anomalies.push({
        id: 'hype_trap',
        label: 'Hype vs. QIB Gap',
        tone: 'red',
        detail: `GMP (${gmpPct.toFixed(0)}%) runs ahead of QIB (${qib.toFixed(1)}x).`
      });
    } else if (qib !== null && gmpPct !== null && qib >= policy.qib_backing_x && gmpPct >= policy.gmp_backing_pct) {
      anomalies.push({
        id: 'institutional_aligned',
        label: 'Institutional Alignment',
        tone: 'green',
        detail: `QIB (${qib.toFixed(1)}x) and GMP (${gmpPct.toFixed(0)}%) are directionally aligned.`
      });
    }
  }

  const availableCore = [qib, nii, retail, gmpPct, freshPct, ofsPct, pe].filter((value) => value !== null).length;
  // Why: Confidence is evidence coverage plus freshness credit; stale feeds cap confidence before scoring a stance.
  const freshnessCredit = freshness === 'fresh' ? 28 : freshness === 'warn' ? 18 : 5;
  let confidencePct = Math.round((availableCore / 7) * 72 + freshnessCredit);
  if (freshness === 'stale') confidencePct = Math.min(confidencePct, 35);
  if (availableCore === 0) confidencePct = 0;
  const confidence: BrainAssessment['confidence'] = confidencePct >= 75 ? 'High' : confidencePct >= 45 ? 'Medium' : 'Low';
  score = availableCore === 0 ? 0 : Math.max(5, Math.min(98, Math.round(score)));
  const strongVerdictBlocked = freshness !== 'fresh' || qib === null || availableCore < 3;
  const uncertainty = Math.max(10, Math.round((100 - confidencePct) * 0.45));
  const uncertaintyBand = {
    low: Math.max(0, score - uncertainty),
    high: Math.min(100, score + uncertainty)
  };

  let stance: BrainAssessment['stance'] = availableCore === 0
    ? 'Selective / Watch'
    : score >= policy.stance_strong_score ? 'Strong Setup' : score >= policy.stance_watch_score ? 'Selective / Watch' : 'High Caution';
  if (stance === 'Strong Setup' && strongVerdictBlocked) stance = 'Selective / Watch';
  const tone: BrainAssessment['tone'] =
    stance === 'Strong Setup' ? 'green' : stance === 'Selective / Watch' ? 'amber' : 'red';

  if (factors.length === 0) factors.push('Limited live metrics — unavailable fields are not assumed.');
  if (reasoningEffort === 'fast') {
    trace.push({
      stage: 'quick-check',
      title: 'Fast deterministic check',
      detail: `QIB/GMP and available issue-mix fields produce a preliminary score of ${score}/100. Feed freshness: ${freshness}.`,
      fields: fieldsUsed.filter((field) => ['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct'].includes(field))
    });
  } else {
    trace.push({
      stage: 'scorecard',
      title: 'Multi-factor scorecard',
      detail: factors.join(' '),
      fields: fieldsUsed.filter((field) => !['ev_per_pan'].includes(field))
    });
    if (reasoningEffort === 'deep') {
      trace.push({
        stage: 'draft',
        title: 'Draft hypothesis',
        detail: factors.length ? factors.slice(0, 2).join(' ') : 'No material positive evidence is available in this snapshot.',
        fields: fieldsUsed
      });
      trace.push({
        stage: 'counter-case',
        title: 'Counter-case / bear critique',
        detail: anomalies.filter((item) => item.tone !== 'green').map((item) => item.detail).join(' ') || 'No explicit bear signal was found in available fields; this is not proof of safety.',
        fields: anomalies.filter((item) => item.tone !== 'green').map((item) => item.id)
      });
      trace.push({
        stage: 'evidence-check',
        title: 'Evidence check',
        detail: `Unavailable: ${fieldsMissing.length ? fieldsMissing.join(', ') : 'none identified'}. Feed freshness: ${freshness}.`,
        fields: fieldsMissing
      });
    }
  }
  if (reasoningEffort !== 'fast') {
    trace.push({
      stage: 'verdict',
      title: reasoningEffort === 'deep' ? 'Calibrated verdict' : 'Evidence-weighted verdict',
      detail: `${stance} · evidence confidence ${confidencePct}% · score uncertainty ${uncertaintyBand.low}–${uncertaintyBand.high}/100${strongVerdictBlocked ? ' · strong verdict blocked by stale/incomplete evidence' : ''}.`,
      fields: ['score', 'confidencePct', 'freshness']
    });
  }

  return {
    score,
    confidence,
    confidencePct,
    uncertaintyBand,
    stance,
    tone,
    reasoningEffort,
    freshness,
    strongVerdictBlocked,
    anomalies: anomalies.slice(0, 3),
    factors: factors.slice(0, 5),
    fieldsUsed: [...new Set(fieldsUsed)],
    fieldsMissing: [...new Set(fieldsMissing)],
    trace
  };
}
